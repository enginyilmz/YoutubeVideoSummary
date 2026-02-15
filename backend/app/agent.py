"""
GERÇEK AI Agent - Gemini Karar Veriyor
======================================

AGENTIC LOOP mantığı aynı, sadece LLM değişti:
  Anthropic Claude → Google Gemini

Döngü hâlâ aynı:
    while True:
        Gemini'ye sor: "Ne yapmalıyım?"
        Gemini karar verir → bir tool çağırır (function call)
        Tool sonucunu Gemini'ye gönder
        Gemini tekrar düşünür → başka tool çağırır veya "bittim" der

Google'ın tool use'una "function calling" diyor.
Mantık birebir aynı, sadece format farklı.
"""

import os
import json
from typing import Callable
from dataclasses import dataclass, field

from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Tool:
    """Agent'ın kullanabileceği bir araç."""
    name: str
    description: str
    parameters: dict    # JSON Schema formatında parametreler
    fn: Callable        # Araç çağrılınca çalışan fonksiyon


@dataclass
class AgentStep:
    """Agent'ın attığı her adımın kaydı"""
    type: str       # "thinking" | "tool_call" | "tool_result" | "final_answer"
    content: str
    tool_name: str | None = None


class Agent:
    """
    Gerçek AI Agent — Gemini karar veriyor.

    AGENTIC LOOP:
    ┌─────────────────────────────────────────────────┐
    │  1. Kullanıcı görevi + tool tanımları →           │
    │     Gemini'ye gönder                              │
    │                                                   │
    │  2. Gemini yanıt verir:                           │
    │     ├─ Function call? → Tool'u çalıştır,          │
    │     │   sonucu Gemini'ye geri gönder → 2'ye dön   │
    │     └─ Metin yanıt? → İş bitti, döngüden çık     │
    └─────────────────────────────────────────────────┘
    """

    MODEL = "gemini-2.0-flash-lite"

    def __init__(self, name: str, system_prompt: str):
        self.name = name
        self.system_prompt = system_prompt
        self.tools: dict[str, Tool] = {}
        self.steps: list[AgentStep] = []
        self.client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
        self.total_input_tokens = 0
        self.total_output_tokens = 0

    def register_tool(self, tool: Tool):
        """Agent'a yeni bir araç ekle."""
        self.tools[tool.name] = tool

    def _get_tools_schema(self) -> list[types.Tool]:
        """
        Araçları Google Gemini formatına çevir.
        Gemini buna "function declaration" diyor.
        """
        function_declarations = []
        for tool in self.tools.values():
            function_declarations.append(types.FunctionDeclaration(
                name=tool.name,
                description=tool.description,
                parameters=types.Schema(
                    type="OBJECT",
                    properties={
                        k: types.Schema(
                            type="STRING",
                            description=v.get("description", ""),
                        )
                        for k, v in tool.parameters.items()
                    },
                    required=list(tool.parameters.keys()),
                ),
            ))
        return [types.Tool(function_declarations=function_declarations)]

    async def run(self, user_message: str) -> dict:
        """
        ★ AGENTIC LOOP — Agent'ın kalbi ★

        Gemini ile döngü:
        - Gemini function call yaparsa → tool çalıştır, sonucu gönder
        - Gemini metin yanıt verirse → döngüyü bitir
        """
        self.steps = []

        # Gemini conversation history
        contents = [
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_message)],
            )
        ]

        # ═══════════════════════════════════
        #  AGENTIC LOOP BAŞLIYOR
        # ═══════════════════════════════════
        max_iterations = 10
        for iteration in range(max_iterations):

            # ── Adım 1: Gemini'ye mesaj gönder ──
            response = self.client.models.generate_content(
                model=self.MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=self.system_prompt,
                    tools=self._get_tools_schema(),
                ),
            )

            # Token kullanımını topla
            if response.usage_metadata:
                self.total_input_tokens += response.usage_metadata.prompt_token_count or 0
                self.total_output_tokens += response.usage_metadata.candidates_token_count or 0

            # ── Adım 2: Gemini'nin yanıtını analiz et ──
            candidate = response.candidates[0]
            parts = candidate.content.parts

            # Function call var mı kontrol et
            function_calls = [p for p in parts if p.function_call]

            if function_calls:
                # Gemini tool çağırmak istiyor!
                # Önce Gemini'nin yanıtını history'ye ekle
                contents.append(candidate.content)

                # Metin kısımlarını (düşünce süreci) kaydet
                for part in parts:
                    if part.text and part.text.strip():
                        self.steps.append(AgentStep(
                            type="thinking",
                            content=part.text,
                        ))

                # Her function call için tool'u çalıştır
                function_response_parts = []
                for part in function_calls:
                    fc = part.function_call
                    tool_name = fc.name
                    tool_args = dict(fc.args) if fc.args else {}

                    self.steps.append(AgentStep(
                        type="tool_call",
                        content=f"{tool_name} çağrılıyor",
                        tool_name=tool_name,
                    ))

                    # Tool'u çalıştır
                    tool = self.tools.get(tool_name)
                    if tool:
                        try:
                            result = await tool.fn(tool_args)
                            self.steps.append(AgentStep(
                                type="tool_result",
                                content=f"{tool_name} tamamlandı",
                                tool_name=tool_name,
                            ))
                        except Exception as e:
                            result = {"error": str(e)}
                            self.steps.append(AgentStep(
                                type="tool_result",
                                content=f"{tool_name} hata: {str(e)}",
                                tool_name=tool_name,
                            ))
                    else:
                        result = {"error": f"Tool bulunamadı: {tool_name}"}

                    # Function response oluştur
                    function_response_parts.append(
                        types.Part.from_function_response(
                            name=tool_name,
                            response=result,
                        )
                    )

                # Tool sonuçlarını Gemini'ye geri gönder → döngü devam eder
                contents.append(
                    types.Content(
                        role="user",
                        parts=function_response_parts,
                    )
                )

            else:
                # Gemini function call yapmadı → Final yanıtı verdi
                # → Döngü biter!
                final_text = ""
                for part in parts:
                    if part.text:
                        final_text += part.text

                self.steps.append(AgentStep(
                    type="final_answer",
                    content="Agent görevi tamamladı",
                ))

                return {
                    "success": True,
                    "answer": final_text,
                    "steps": self._get_steps_summary(),
                    "iterations": iteration + 1,
                    "model": self.MODEL,
                    "usage": self._get_usage(),
                }

        return {
            "success": False,
            "error": "Agent maksimum adım sayısına ulaştı",
            "steps": self._get_steps_summary(),
            "iterations": max_iterations,
            "model": self.MODEL,
            "usage": self._get_usage(),
        }

    def _get_usage(self) -> dict:
        """Token kullanım bilgisini döndür"""
        return {
            "input_tokens": self.total_input_tokens,
            "output_tokens": self.total_output_tokens,
            "total_tokens": self.total_input_tokens + self.total_output_tokens,
        }

    def _get_steps_summary(self) -> list[dict]:
        """Adımların özetini döndür"""
        return [
            {
                "type": step.type,
                "content": step.content,
                "tool_name": step.tool_name,
            }
            for step in self.steps
        ]
