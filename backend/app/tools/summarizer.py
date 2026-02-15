"""
Summarizer Tool - Kaldırıldı!
==============================

NEDEN? Çünkü artık GERÇEK bir agent kullanıyoruz.

Önceki versiyonda bu tool ayrı bir Claude API çağrısı yapıyordu.
Ama şimdi agent'ın kendisi zaten Claude. Agent transkripti aldıktan
sonra KENDİSİ özetliyor — ayrı bir tool'a gerek yok.

Bu dosya sadece açıklama amaçlı duruyor.
Gerçek bir agent'ta tool'lar dış dünya ile etkileşim içindir:
- API çağrısı (YouTube, database, vb.)
- Dosya okuma/yazma
- Web scraping
- Hesaplama

"Düşünme" ve "özetleme" agent'ın KENDİ yeteneğidir, tool değildir.
"""
