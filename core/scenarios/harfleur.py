"""Siege scenario for Harfleur 1415. Class B/C/D receipts only."""


def harfleur(relief=None):
    return dict(
        # At least 2,300 men-at-arms and 9,000 archers landed (Curry 2005 p.70;
        # Mortimer 2009 p.324). The chain replaces this with the dealt army's size.
        besieger=11300, garrison=400, town_food_days=55,
        # Left to hold the town: 300 men-at-arms and 900 archers (Sumption 2015 p.441).
        garrison_left=1200,
        guns_rate=0.034,        # 12 great guns vs strong walls: ~30d to practicable (B receipt)
        camp_factor=2.2,        # marshy ground, August heat, shellfish (C receipt)
        sea_supply=True, relief_day=relief, storm_threshold=0.30,
        season_pressure=1.0, max_days=70,
    )


def harfleur_relief25():
    return harfleur(relief=25)
