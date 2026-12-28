"""Search titles and learning notes for the English Teacher archive."""
import re
import unicodedata
from html import escape as h

TOPICS = dict(zip("""Booking a room|Returning a purchase|Getting around by public transit|Delivering a project|At the library|Renting an apartment|Mailing a package|Following a recipe|Laundry day|When the power goes out|At the airport|Trying on clothes|Talking about the weather|At a restaurant|Talking about movies|On a video call|At the bank|Car trouble|At the hair salon|At a museum|Home repairs|Taking photos|At a coffee shop|First day at the gym""".split("|"),
    """otel rezervasyonu|ürün iadesi|toplu taşıma|proje teslimi|kütüphane|ev kiralama|kargo|yemek tarifi|çamaşır yıkama|elektrik kesintisi|havalimanı|kıyafet alışverişi|hava durumu|restoran|sinema|görüntülü görüşme|banka|araba arızası|kuaför|müze|ev tamiri|fotoğrafçılık|kafe|spor salonu""".split("|"), strict=True))

NOTES = {
    "im-on-my-way": "Yola çıktığını haber verirken kullanırsın. “I’m on my way home” eve doğru yoldayım demektir.",
    "im-tied-up": "Bir işle meşgul olduğun için başka bir şeye vakit ayıramadığında kullanılır. “I’m tied up until noon” öğlene kadar meşgulüm demektir.",
    "it-slipped-my-mind": "Yapmayı düşündüğün bir şeyi unuttuğunda söylenir. Geçmiş zaman için “slipped” kullanılır.",
    "let-me-sleep-on-it": "Önemli bir karar için hemen yanıt vermek istemediğinde düşünmek üzere süre istersin.",
    "it-rings-a-bell": "Bir isim veya yer tanıdık geliyor ama ayrıntıları hatırlayamıyorsan bu ifadeyi kullanabilirsin.",
    "lets-call-it-a-day": "Toplantıyı veya çalışmayı o gün için bitirmeyi önerir. “Let’s” konuşan kişiyi de öneriye dahil eder.",
    "that-works-for-me": "Birinin önerdiği saati veya planı kabul ederken kullanılır. “Friday works for me” cuma bana uyar demektir.",
    "give-me-a-heads-up": "Bir gelişmeyi önceden haber vermesini istediğin kişiye söyleyebilirsin. Daha nazik bir soru için “Could you give me a heads-up?” diyebilirsin.",
    "im-all-ears": "Karşındaki kişiye tüm dikkatini verdiğini anlatır. Biri sana haber vereceğini söylediğinde “Go ahead, I’m all ears” diyebilirsin.",
    "you-can-count-on-me": "Birine yardım edeceğine dair güven verir. “Count on”dan sonra güvenilen kişi gelir.",
    "lets-play-it-by-ear": "Önceden kesin bir plan yapmadan koşullara göre hareket etmeyi önerirsin.",
    "it-comes-in-handy": "Bir eşyanın belirli bir durumda işe yaradığını anlatır. Gelecek için “It’ll come in handy” diyebilirsin.",
    "lets-call-it-even": "Karşılıklı borç veya iyiliklerden sonra hesabı kapatmayı teklif edersin.",
    "im-running-late": "Bir yere zamanında yetişemeyeceğini haber verirken kullanılır. “I’m running ten minutes late” on dakika gecikeceğim demektir.",
    "im-up-for-it": "Bir etkinliğe katılmak istediğini belirtir. “I’m up for a walk” yürüyüşe varım demektir.",
    "ill-get-back-to-you": "Bir bilgiyi kontrol edip daha sonra yanıt vereceğini söylersin. “By Friday” eklersen en geç cumaya kadar döneceğini belirtirsin.",
    "need-a-hand": "Yardım teklif etmek için “Do you need a hand?” sorusunu günlük konuşmada böyle kısaltabilirsin.",
    "its-a-long-shot": "Başarı ihtimali düşük bir girişimden söz ederken kullanılır. “It’s a long shot, but let’s try” şansımız az ama deneyelim demektir.",
    "i-didnt-catch-that": "Söyleneni duyamadığında ardından “Could you repeat that?” diyerek tekrarlanmasını isteyebilirsin.",
    "i-owe-you-one": "Sana yardım eden birine iyiliğinin karşılığını vereceğini söylemenin samimi bir yoludur.",
    "im-in-no-rush": "Birine acele etmesine gerek olmadığını söylemek için “Take your time” ile birlikte kullanabilirsin.",
    "that-makes-sense": "Bir açıklamanın sana mantıklı geldiğini belirtir. Karşıt anlam için “That doesn’t make sense” denir.",
    "sounds-like-a-plan": "Bir öneriyi samimi bir şekilde kabul ederken kullanılır. Tam cümlede başına “That” gelir.",
    "i-could-use-a-break": "Dinlenmeye ihtiyacın olduğunu dolaylı olarak anlatır. “I could use some help” de biraz yardım iyi olur demektir.",
    "pretend": "Bir eylemi yapıyormuş gibi görünmek için “pretend to”dan sonra fiilin yalın hâli gelir. “Pretend to be asleep” uyuyor numarası yapmak demektir. “Let’s pretend” ile bir hayal oyunu da başlatabilirsin.",
    "afford": "“Can afford” bir şeye paran veya imkânın yettiğinde kullanılır. Ardından bir isim ya da “to” ve fiil gelebilir. “We can’t afford to wait” derken beklemenin bedelinin ağır olacağını söylersin.",
    "worth": "Bir şeyin yapmaya değdiğini söylerken “worth”ten sonra fiil -ing alır. “It’s worth trying” denemeye değer demektir.",
    "notice": "Bir ayrıntıyı fark ettiğinde “notice” kullanabilirsin. “Did you notice the change?” değişikliği fark edip etmediğini sorar.",
    "deserve": "“You deserve a break” bir molayı hak ettiğini anlatır. Bir eylemden önce “deserve to” kullanılır.",
    "overcome": "“Overcome” engel veya korkuyla birlikte kullanılır. Geçmiş zamanda “overcame”, “have” ile birlikte “overcome” olur.",
    "adapt": "Yeni bir ortama uyum sağlamak için “adapt to” kullanılır. “I adapted to the cold” soğuğa alıştım demektir.",
    "avoid": "“Avoid”dan sonra başka bir fiil gelirse -ing alır. Örneğin “avoid driving” araç kullanmaktan kaçınmak demektir.",
    "remind": "“Remind me to call” aramamı hatırlat demektir. “You remind me of my sister” ise bana kız kardeşimi hatırlatıyorsun anlamına gelir.",
    "manage": "“Manage a team” bir ekibi yönetmektir. “Manage to finish” ise zorluğa rağmen bitirmeyi başarmaktır.",
    "improve": "“My English improved” İngilizcem gelişti demektir. “I improved my English” dediğinde kendi çabanı vurgularsın.",
    "ill-pass": "Bir teklifi nazikçe geri çevirmek için sonuna “thanks” ekleyebilirsin. “I’ll pass, thanks” bir ikramı ya da daveti reddederken kullanılır.",
    "im-just-looking": "Mağazada görevli yardım teklif ettiğinde söyleyebilirsin. Başına “Thanks” eklemek yanıtı daha nazik kılar.",
    "im-a-bit-rusty": "Bir süre ara verdiğin beceriden söz ederken kullanılır. “A bit” ifadenin tonunu yumuşatır.",
    "i-lost-track-of-time": "Bir işe veya sohbete dalıp saati unuttuğunda kullanılır. Gecikmeni açıklarken başına “Sorry” ekleyebilirsin.",
    "im-on-the-fence": "İki seçenek arasında kaldığında kullanılır. Karar veremediğin konuyu “about” ile ekleyebilirsin.",
    "its-on-me": "Hesabı ödemeyi teklif ederken kullanılır. “Lunch is on me” öğle yemeğini ben ısmarlıyorum demektir.",
    "can-i-take-a-rain-check": "Bir daveti o an kabul edemediğinde ama başka bir gün katılmak istediğinde söyleyebilirsin.",
    "it-depends": "Yanıtın hangi koşula bağlı olduğunu “on” ile ekleyebilirsin. “It depends on the weather” hava durumuna bağlı demektir.",
}


def slug(text):
    text = text.strip().replace("’", "").replace("'", "").replace("I", "ı").lower().replace("ı", "i")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub("[^a-z0-9]+", "-", text).strip("-")


def describe(d, stem):
    kind, term, tr = d["kind"], d["phrase"].strip(), d["translation"].strip()
    key = slug(term)
    display = term[0].upper() + term[1:]
    pairs = d.get("words") or d.get("examples") or []
    d["note"] = NOTES.get(key, "") if kind in ("phrase", "teacher") else ""
    if kind == "words":
        topic = TOPICS.get(term, tr.strip("."))
        heading = f"İngilizce {topic} kelimeleri"
        name = slug(heading)
        terms = [p["english"] for p in pairs]
        desc = f"{heading}. {', '.join(terms[:-1])} ve {terms[-1]} kelimelerini dinle, Türkçe anlamlarını gör."
        answer = f"{term} · {tr}"
    elif kind == "ab":
        heading = f"“{tr}” İngilizce nasıl söylenir?"
        name = slug(tr) + "-ingilizce-nasil-soylenir"
        desc = f"{heading} İki seçeneği dinle ve aralarındaki anlam farkını açıklamalı cevapla öğren."
        answer = "İki seçeneği dinle ve Türkçe cümleye uyanı seç."
    elif kind == "quiz":
        heading = f"İngilizce {display} testi"
        name = slug(heading)
        desc = f"{term.capitalize()} ile üç kısa soru çöz. “{pairs[0]['turkish']}” cümlesinin İngilizcesini seç, doğru yanıtları dinle."
        answer = "Her soru için bir seçenek belirle. Sonra cevaplarını kontrol et."
    else:
        heading = display.rstrip(".?!") + " ne demek?"
        name = key + "-ne-demek"
        if stem == "2026-12-28-16" and key == "afford":
            heading = "Can afford nasıl kullanılır?"
            name = "can-afford-nasil-kullanilir"
        answer = f"“{display.rstrip('.')}” Türkçede “{tr.rstrip('.')}” anlamına gelir."
        desc = f"{answer} “{pairs[0]['english']}” örneğini dinle ve Türkçe karşılığını gör." if pairs else answer
    return name, heading, answer, desc


def related(d, lessons):
    def tokens(row):
        text = row["phrase"] + " " + " ".join(x["english"] for x in row.get("words", []))
        return set(slug(text).split("-")) - set("i im it its he she the for an a is to on at of in that me and".split())
    focus = tokens(d)
    def rank(item):
        return (item["phrase"].lower() == d["phrase"].lower(), len(focus & tokens(item)), item["kind"] == d["kind"])
    matches = sorted((row for row in lessons if row is not d), key=rank, reverse=True)[:3]
    return "".join(f'<li><a href="../../{item["path"]}">{h(item["heading"])}</a></li>' for item in matches)
