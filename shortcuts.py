"""What Core can open without seeing the screen. Spoken shortcuts and the agent's plan share this one table."""
from urllib.parse import quote, urlsplit

from inputs import normalize

OPEN = {"افتح", "افتحلي", "حل", "حلي", "open", "ouvre", "lance"}
FILLERS = {"my", "the", "mon", "mes", "le", "la", "les"}

# Name: (what Windows opens, how people say it). Write Arabic without hamza and without a leading ال.
PLACES = {
    "Gmail": ("https://mail.google.com/", ["gmail", "email", "mail", "ايميل", "ايمايل", "جيميل", "ميل", "مايل", "بريد"]),
    "YouTube": ("https://www.youtube.com/", ["youtube", "يوتيوب", "يوتوب"]),
    "Google": ("https://www.google.com/", ["google", "internet", "غوغل", "جوجل", "قوقل", "انترنت", "انترنات"]),
    "Google Maps": ("https://www.google.com/maps", ["maps", "google maps", "ماب", "خرائط", "خريطة"]),
    "Facebook": ("https://www.facebook.com/", ["facebook", "فيسبوك", "فايسبوك"]),
    "WhatsApp": ("https://web.whatsapp.com/", ["whatsapp", "واتساب", "واتس"]),
    "Chrome": ("chrome", ["chrome", "google chrome", "كروم"]),
    "Word": ("winword", ["word", "وورد"]),
    "Excel": ("excel", ["excel", "اكسل"]),
    "PowerPoint": ("powerpnt", ["powerpoint", "باوربوينت"]),
    "Notepad": ("notepad", ["notepad", "bloc-notes", "نوت"]),
    "Calculator": ("calc", ["calculator", "calculatrice", "حاسبة"]),
    "Files": ("explorer", ["files", "fichiers", "ملفات"]),
}
HOSTS = {urlsplit(target).netloc for target, _ in PLACES.values()} - {""}

def find(text):
    """The (name, target) of a complete phrase such as "open my email", or None."""
    verb, _, rest = normalize(text).partition(" ")
    said = " ".join(word for word in rest.split() if word not in FILLERS).removeprefix("l'").removeprefix("ال")
    if verb in OPEN:
        return next(((name, target) for name, (target, names) in PLACES.items() if said in names), None)

def resolve(item):
    """What to open for a name or an address that the model wrote, or None if it is not in the table."""
    if item in PLACES:
        return PLACES[item][0]
    url = quote(item, safe=":/?#[]@!$&'()*+,;=%")
    # The whole netloc must match: browsers and urlsplit disagree on where a malformed host ends.
    return url if url.startswith("https://") and urlsplit(url).netloc in HOSTS else None
