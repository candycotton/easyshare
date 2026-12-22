"""Generation prompts per background category. Kept in one file so the look can be tuned."""

STYLE = ("analog 35mm film photograph, Kodak Portra 400, muted earthy palette of ivory, sand, clay, olive and deep indigo, "
         "minimalist composition, soft natural light, subtle film grain, calm and quiet mood, "
         "large area of clean empty negative space in the {space} of the frame for text")
NEGATIVE = ("no text, no letters, no calligraphy, no watermark, no logo, no people, no faces, no hands, no animals, "
            "no gold ornaments, no glossy CGI, no HDR, no oversaturated colours, no fantasy elements")

SUBJECTS = {
    ("nature", "water"): "still water surface with gentle ripples, soft overcast light",
    ("nature", "ocean"): "calm ocean horizon at dusk, long exposure, low horizon line",
    ("nature", "rain"): "raindrops on a window glass, blurred muted street light behind, evening",
    ("nature", "desert"): "smooth sand dunes of the Moroccan Sahara in low morning sun, long soft shadows",
    ("nature", "olive_trees"): "old olive tree branches against a pale sky, Moroccan countryside, afternoon light",
    ("nature", "mountains"): "layered Atlas mountain ridges fading into morning haze",
    ("nature", "clouds"): "soft high clouds in a pale sky, wide and empty",
    ("nature", "moonlight"): "crescent moon in a deep indigo night sky above a quiet horizon, faint clouds",
    ("architecture", "riad"): "quiet Moroccan riad courtyard, plaster walls, a small fountain, morning light, seen from a corner",
    ("architecture", "arches"): "a row of plain Islamic horseshoe arches in warm plaster, light and shadow",
    ("architecture", "mosque_corridor"): "long empty mosque corridor with repeating arches and soft side light",
    ("architecture", "window_shadows"): "geometric window lattice shadow falling across a plain tadelakt wall, late sun",
    ("architecture", "plaster_wall"): "close view of a hand-finished lime plaster wall with gentle texture and soft light",
    ("abstract", "linen"): "folds of undyed linen fabric catching soft window light",
    ("abstract", "ink_in_water"): "slow clouds of clay-coloured ink dispersing in clear water, macro",
    ("abstract", "reflections"): "soft reflections of light on a water surface, abstract, out of focus",
    ("abstract", "light_rays"): "rays of morning light through a high window into a dim plaster room",
    ("abstract", "floating_dust"): "floating dust particles in a beam of light in a dark quiet room",
    ("abstract", "texture"): "subtle textured handmade paper surface, raking light",
    ("archival", "vintage_morocco"): "1950s style faded photograph of an empty Moroccan medina alley",
    ("archival", "historic_architecture"): "faded vintage photograph of a historic Moroccan madrasa courtyard, empty",
    ("archival", "daily_life"): "faded vintage photograph of a quiet Moroccan doorway with a wooden door and pots, no people",
}

MOTION = {
    "water": "gentle water ripples spreading slowly", "ocean": "slow waves rolling softly onto the horizon",
    "rain": "raindrops running slowly down the glass", "desert": "fine sand drifting slowly across the dunes",
    "olive_trees": "olive branches moving gently in the wind", "mountains": "haze drifting slowly between ridges",
    "clouds": "clouds moving slowly across the sky", "moonlight": "thin clouds drifting slowly past the moon",
    "riad": "sunlight moving slowly across the courtyard walls", "arches": "light shifting slowly over the arches",
    "mosque_corridor": "soft light slowly brightening along the corridor",
    "window_shadows": "the lattice shadow moving slowly across the wall", "plaster_wall": "light moving slowly over the plaster",
    "linen": "linen curtain moving gently in a breeze", "ink_in_water": "ink slowly unfurling in water",
    "reflections": "reflections shimmering slowly", "light_rays": "light rays shifting slowly, dust drifting",
    "floating_dust": "dust particles floating slowly in the light beam", "texture": "light sweeping slowly over the surface",
    "vintage_morocco": "very subtle film flicker, light changing slowly", "historic_architecture": "very slow light change",
    "daily_life": "very subtle film flicker",
}
MOTION_STYLE = ("static camera or extremely slow push-in, slow natural movement only, no cuts, no transitions, "
                "no people, cinematic 35mm film look, seamless and calm")


def image_prompt(category, subcategory, space="upper third"):
    subject = SUBJECTS.get((category, subcategory), subcategory.replace("_", " "))
    return f"{subject}. {STYLE.format(space=space)}. Avoid: {NEGATIVE}."


def video_prompt(subcategory):
    return f"{MOTION.get(subcategory, 'very slow natural movement')}. {MOTION_STYLE}."
