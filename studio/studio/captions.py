"""Captions and hashtags from templates only: no generated religious wording."""
TYPE_HEAD = {
    "quran": "﴿ آيَةٌ وَتَدَبُّرٌ ﴾",
    "hadith": "حَدِيثٌ نَبَوِيٌّ",
    "dua": "دُعَاءٌ 🤲",
    "educational": "فَائِدَةٌ",
    "reflection": "تَأَمُّلٌ",
}
TYPE_TAGS = {
    "quran": ["#قرآن", "#آية", "#تدبر", "#quran", "#quranverses"],
    "hadith": ["#حديث", "#السنة_النبوية", "#hadith", "#sunnah"],
    "dua": ["#دعاء", "#ادعية", "#dua", "#duaa"],
    "educational": ["#فوائد", "#تعلم_دينك", "#islamicknowledge"],
    "reflection": ["#تأمل", "#خواطر", "#reflection"],
}
THEME_TAGS = {
    "hope": "#أمل", "patience": "#صبر", "mercy": "#رحمة", "forgiveness": "#استغفار", "dhikr": "#ذكر",
    "tasbih": "#سبحان_الله", "knowledge": "#طلب_العلم", "heart": "#القلب", "night": "#قيام_الليل",
    "morning": "#أذكار_الصباح", "evening": "#أذكار_المساء", "distress": "#الفرج", "rain": "#المطر",
    "trust": "#توكل", "gratitude": "#الحمد_لله", "guidance": "#هداية",
}


def caption(cfg, item, spec):
    lines = [spec.get("label") or TYPE_HEAD.get(item["type"], "")]
    lines.append(spec["arabic"])
    if spec.get("note"):
        lines.append(spec["note"])
    if spec.get("translation"):
        lines += ["", spec["translation"]]
    if spec.get("source"):
        lines += ["", spec["source"]]
    tags = list(dict.fromkeys(TYPE_TAGS.get(item["type"], []) + [THEME_TAGS[t] for t in item.get("theme", []) if t in THEME_TAGS]
                              + cfg["captions"]["base_hashtags"]))[: cfg["captions"]["max_hashtags"]]
    return "\n".join(l for l in lines if l is not None).strip() + "\n\n" + " ".join(tags)
