"""Editorial path guidance; hero and Knowledge descriptions come from the snapshot."""
from pathlib import Path

KNOWLEDGE = {
    "Dart Monkey": "ExtraDartPops IncreasedLifespan 4And4 ForceVsForce CrossbowReach MasterDoubleCross BonusMonkey",
    "Boomerang Monkey": "CheapRangs ExtraBounce RecurringRangs HardPress LongTurbo BionicAugmentation",
    "Bomb Shooter": "FraggyFrags BudgetClusters MegaMauler ViolentImpact",
    "Tack Shooter": "FastTackAttacks HardTacks PoppyBlades BigInferno",
    "Ice Monkey": "IcyChill SoCold BigCryoBlast Hypothermia",
    "Glue Gunner": "FastGlue MoreSplattyGlue AviationGradeGlue CheaperSolution BonusGlueGunner",
    "Sniper Monkey": "CeramicShock CheaperMaiming MasterDefender FlankingManeuvers",
    "Monkey Sub": "NavalUpgrades BreakingBallistic QuadBurst SubAdmiral",
    "Monkey Buccaneer": "NavalUpgrades BigBunch FasterTakedowns TradeAgreements",
    "Heli Pilot": "AirforceUpgrades RapidRazors ChargedChinooks DoorGunner",
    "Mortar Monkey": "ExtraBurnyStuff PaintStripper BudgetBattery ComortaratedStrike ExplosiveEntry",
    "Dartling Gunner": "EmergencyUnlock GorgonStorm CrossTheStreams",
    "Wizard Monkey": "MagicTricks LingeringMagic ArcaneImpale FlameJet HotMagic",
    "Super Monkey": "SuperRange HeavyKnockback StrikeDownTheFalse XrayUltra SunsEnlighten",
    "Ninja Monkey": "CheaperDoubles DiversionTactics DeadlyTranquility HotMagic",
    "Alchemist": "SpeedyBrewing StrongTonic AcidStability",
    "Druid": "WarmOak ColdFront VineRupture TinyTornadoes LingeringMagic HotMagic",
    "Mermonkey": "CoralSharpening MakeASplash TheOceansChosen",
    "Skywarden": "LingeringMagic HotMagic",
    "Banana Farm": "FlatPackBuildings MoreValuableBananas BiggerBanks FarmSubsidy BackroomDeals HealthyBananas BankDeposits",
    "Spike Factory": "OneMoreSpike FirstLastLineOfDefense VeryShreddy HiValueMines",
    "Monkey Village": "FlatPackBuildings InsiderTrades InlandRevenueStreams ToArms",
    "Engineer Monkey": "VigilantSentries ThickerFoams BigTraps",
    "Beast Handler": "TheEarlyBird Philosoraptors",
    "Monkey Ace": "AirforceUpgrades AcceleratedAerodarts TargetedPineapples GunCoolant AeronauticSubsidy Wingmonkey",
}


def profiles():
    data = {}
    for line in Path(__file__).with_name("intelligence.txt").read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        if line.startswith("["):
            owner = line[1:-1]
            if owner in data:
                raise ValueError(owner)
            data[owner] = {}
            continue
        lane, placement, partners, weakness, progression, hero = line.split("|")
        if lane not in ("1", "2", "3") or lane in data[owner]:
            raise ValueError((owner, lane))
        data[owner][lane] = dict(placement=placement, partners=partners, weakness=weakness,
                                 progression=progression, hero=hero)
    if any(len(paths) != 3 for paths in data.values()):
        raise ValueError("Incomplete strategy profiles")
    return data


def assemble(towers, heroes, knowledge):
    lookup = {r["ID"]: r for r in knowledge}
    data = {}
    for owner, paths in profiles().items():
        if owner not in towers:
            continue
        entries = {}
        for lane, profile in paths.items():
            hero, level = profile["hero"].split(":")
            hero_desc = heroes.get(hero, {}).get("levels", {}).get(level, {}).get("desc")
            entries[lane] = {**profile, "hero": {"id": hero, "level": int(level), "desc": hero_desc} if hero_desc else None}
        ids = KNOWLEDGE.get(owner, "VeteranMonkeyTraining").split()
        entries["knowledge"] = [{"id": k, "name": lookup[k]["Name"], "desc": lookup[k]["Description"]}
                                for k in ids if k in lookup]
        data[owner] = entries
    return data
