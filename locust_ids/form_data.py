"""Port of com.ids.bot.util.FormDataPool.

WARNING (copied from the Java source): SUBJECTS must match contact.html's
<select> options verbatim (Turkish, not translated) or the real form submit
would fail client-side selectByVisibleText — here we submit directly via
POST so it isn't strictly required, but keep them in sync for realism.
"""
import random

NAMES = [
    "Ahmet Yılmaz", "Ayşe Kaya", "Mehmet Demir", "Fatma Çelik", "Ali Şahin",
    "Zeynep Arslan", "Mustafa Öztürk", "Elif Yıldız", "Emre Doğan", "Selin Aydın",
]

EMAILS = [
    "ahmet.yilmaz@example.com", "ayse.kaya@example.com", "mehmet.demir@example.com",
    "fatma.celik@example.com", "ali.sahin@example.com", "zeynep.arslan@example.com",
    "mustafa.ozturk@example.com", "elif.yildiz@example.com", "emre.dogan@example.com",
    "selin.aydin@example.com",
]

SUBJECTS = ["Genel Bilgi", "Sipariş Durumu", "Teknik Destek", "Diğer"]

MESSAGES = [
    "Merhaba, geçen hafta verdiğim siparişin durumunu öğrenmek istiyorum. Takip numarasını alamadım.",
    "Satın aldığım ürün açıklama ile uyuşmuyor, iade işlemi başlatmak istiyorum.",
    "Web sitesinde belirtilen garanti şartları hakkında bilgi alabilir miyim?",
    "Toplu alım için özel fiyat teklifi almak istiyorum, nasıl iletişime geçebilirim?",
    "Ürünü teslim aldım fakat kutu hasarlıydı. Değişim yapabilir misiniz?",
]


def random_name() -> str:
    return random.choice(NAMES)


def random_email() -> str:
    return random.choice(EMAILS)


def random_subject() -> str:
    return random.choice(SUBJECTS)


def random_message() -> str:
    return random.choice(MESSAGES)
