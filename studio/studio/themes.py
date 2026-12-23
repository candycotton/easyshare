"""Theme → background mapping. Rules are explicit so the owner can read and edit them."""
from . import arabic

# theme word → ordered list of (category, subcategory) that suit it
THEME_BACKGROUNDS = {
    "hope": [("abstract", "light_rays"), ("nature", "clouds"), ("architecture", "window_shadows")],
    "ease": [("nature", "desert"), ("abstract", "light_rays")],
    "patience": [("nature", "desert"), ("nature", "mountains"), ("architecture", "plaster_wall")],
    "trust": [("nature", "mountains"), ("nature", "olive_trees")],
    "mercy": [("nature", "rain"), ("nature", "water")],
    "rain": [("nature", "rain")],
    "forgiveness": [("nature", "water"), ("abstract", "ink_in_water"), ("nature", "rain")],
    "dhikr": [("architecture", "mosque_corridor"), ("abstract", "floating_dust"), ("architecture", "arches")],
    "tasbih": [("abstract", "linen"), ("architecture", "plaster_wall")],
    "tranquility": [("nature", "water"), ("abstract", "linen"), ("nature", "ocean")],
    "heart": [("abstract", "reflections"), ("abstract", "linen")],
    "sincerity": [("abstract", "texture"), ("architecture", "plaster_wall")],
    "steadfastness": [("nature", "mountains"), ("architecture", "arches")],
    "night": [("nature", "moonlight"), ("architecture", "mosque_corridor")],
    "evening": [("nature", "moonlight"), ("architecture", "window_shadows")],
    "morning": [("architecture", "window_shadows"), ("abstract", "light_rays"), ("architecture", "riad")],
    "distress": [("nature", "ocean"), ("nature", "clouds"), ("nature", "moonlight")],
    "relief": [("abstract", "light_rays"), ("nature", "clouds")],
    "knowledge": [("archival", "historic_architecture"), ("architecture", "riad"), ("architecture", "arches")],
    "path": [("architecture", "mosque_corridor"), ("nature", "desert")],
    "guidance": [("abstract", "light_rays"), ("architecture", "arches")],
    "contentment": [("architecture", "riad"), ("nature", "olive_trees")],
    "provision": [("nature", "olive_trees"), ("archival", "daily_life")],
    "gratitude": [("nature", "olive_trees"), ("architecture", "riad")],
    "nearness": [("nature", "moonlight"), ("abstract", "floating_dust")],
    "dua": [("architecture", "arches"), ("abstract", "floating_dust")],
    "balance": [("nature", "ocean"), ("nature", "desert")],
    "this_world_and_next": [("nature", "ocean")],
    "life": [("nature", "olive_trees"), ("nature", "water")],
    "light": [("abstract", "light_rays"), ("architecture", "window_shadows")],
}
DEFAULT = [("abstract", "linen"), ("architecture", "plaster_wall"), ("nature", "clouds")]

# keywords in the Arabic text that hint at a theme when the item has none
KEYWORDS = {
    "مطر": "rain", "غيث": "rain", "ليل": "night", "قمر": "night", "صبح": "morning", "يصبح": "morning",
    "يمسي": "evening", "رحم": "mercy", "غفر": "forgiveness", "علم": "knowledge", "قلب": "heart", "قلوب": "heart",
    "ذكر": "dhikr", "سبحان": "tasbih", "يسر": "ease", "صبر": "patience", "هدى": "guidance", "كرب": "distress",
}


def themes_for(item):
    th = list(item.get("theme") or [])
    if not th:
        norm = arabic.normalize(item.get("text", ""))
        th = [t for k, t in KEYWORDS.items() if k in norm]
    return th or ["general"]


def candidate_categories(item):
    out = []
    for t in themes_for(item):
        for c in THEME_BACKGROUNDS.get(t, []):
            if c not in out:
                out.append(c)
    for c in DEFAULT:
        if c not in out:
            out.append(c)
    return out
