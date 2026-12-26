"""Corroboration for narrowly scoped rules on the verified model profile.

Community references are corroboration, never a substitute for decoded masks.
All observations remain modeled, not in-game trials.
"""

REFERENCES = {
    "brickell": ("Monkey Intel, v57.4", "https://todro5912.github.io/btd6-planner/heroes/brickell/",
                 "Level 7 detection includes mines; level 15 improves their damage type.",
                 "57.4; checked against local level descriptions and damage masks"),
    "village": ("Basically Average, Primary Expertise", "https://basicallyaverage.com/btd6-monkeys/",
                "The ballista detects Camo independently of the Village aura.",
                "Historical guide; corroborated by local attack and mask"),
    "sniper": ("BTD6 Japanese mechanics wiki, Sniper Paragon", "https://btd.hiho.jp/wiki/index.php?%E3%82%B9%E3%83%8A%E3%82%A4%E3%83%91%E3%83%BC%E3%83%91%E3%83%A9%E3%82%B4%E3%83%B3=",
               "The main sniper projectile has native Camo detection.",
               "58.2 as reported by source"),
    "sub": ("Basically Average, Pre-Emptive Strike", "https://basicallyaverage.com/btd6-monkeys/",
            "Automatic entrance missiles can damage DDTs without a detection buff.",
            "Historical guide; corroborated by local MOAB-only filter and damage mask"),
    "silas": ("Ninja Kiwi, update 50.0", "https://store.steampowered.com/news/posts/?appgroupname=Bloons+TD+6&appids=960090&enddate=1760487838&feed=steam_community_announcements",
              "Nearby Ice Monkeys generate orbiting ice fragments.",
              "50.0; confirmed in local level 2 description"),
    "corvus": ("BTD6 Japanese mechanics wiki, Corvus", "https://btd.hiho.jp/wiki/index.php?%E3%82%B3%E3%83%AB%E3%83%B4%E3%82%A1%E3%82%B9=",
               "Trample is a manually cast spell unlocked at level 4.",
               "Includes changes through 54.0; confirmed in local level 4 description"),
    "navarch": ("BTD6 Japanese mechanics wiki, Buccaneer Paragon", "https://btd.hiho.jp/wiki/index.php?%E3%83%90%E3%83%83%E3%82%AB%E3%83%8B%E3%82%A2%E3%83%91%E3%83%A9%E3%82%B4%E3%83%B3=",
                "The ship has Camo detection and normal damage.",
                "58.2 as reported by source"),
}


def evidence(keys):
    return [{"title": REFERENCES[k][0], "url": REFERENCES[k][1],
             "claim": REFERENCES[k][2], "version": REFERENCES[k][3],
             "confidence": "Corroborated model inference"} for k in sorted(set(keys))]


# These sources explain a mechanic but do not resolve the remaining filter or
# interaction. Keep them in the review panel, separate from validated rules.
REVIEW_REFERENCES = {
    "Bloonscrapper": ("Ninja Kiwi, v58.2 patch notes",
                      "https://www.reddit.com/r/btd6/comments/1ygfqxv/bloons_td_6_v582_patch_notes/",
                      "Tier 3 top-path DDT targeting now requires valid detection. This does not establish eligibility or damage for the separate shredder and suction paths."),
    "Psi": ("BTD6 Japanese mechanics wiki, Psi",
            "https://btd.hiho.jp/wiki/index.php?%E3%82%B5%E3%82%A4=",
            "Resonance damages nearby Bloons after destruction. The level at which the resonance itself damages DDTs is not established."),
    "Beast Handler": ("BTD6 Japanese mechanics wiki, Beast Handler",
                      "https://btd.hiho.jp/wiki/index.php?%E3%83%93%E3%83%BC%E3%82%B9%E3%83%88%E3%83%8F%E3%83%B3%E3%83%89%E3%83%A9%E3%83%BC=",
                      "Reports Pouakai can attack Lead, but the extracted bird has an additional Lead-sensitive filter. Capture and damage eligibility must be separated."),
    "Ice Monkey": ("Hbomb, Ice Monkeys vs White Bloons",
                   "https://www.youtube.com/watch?v=nDSqxcVw51s",
                   "Demonstrates secondary icicle damage against White Bloons in an older version. The current projectile carries additional filters."),
    "Silas": ("Ninja Kiwi, v50.0 introduction", REFERENCES["silas"][1],
               "Ice Fragments come from nearby Ice Monkeys. This does not prove that they inherit the hero's detection against Camo DDTs."),
    "Monkey Sub": ("BTD6 Japanese mechanics wiki, Nautic Siege Core",
                   "https://btd.hiho.jp/wiki/index.php?%E6%BD%9C%E6%B0%B4%E8%89%A6%E3%83%91%E3%83%A9%E3%82%B4%E3%83%B3=",
                   "Detection is conditional on the paragon. Surfaced, submerged and entrance-missile checks still require separate evidence."),
    "Tack Shooter": ("Basically Average, Inferno Ring",
                     "https://basicallyaverage.com/tack-shooter-best-path-btd6/",
                     "The ring and meteor are separate attacks. Older sources disagree on Purple damage, so the meteor filter remains unresolved."),
}


def review_evidence(owner):
    source = REVIEW_REFERENCES.get(owner)
    if not source:
        return []
    title, url, claim = source
    return [{"title": title, "url": url, "claim": claim,
             "version": "Compared with the verified local model in December 2026",
             "confidence": "Unresolved; reference only"}]
