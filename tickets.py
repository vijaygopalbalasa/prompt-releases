"""Customer tickets for the simulated traffic. Each simulated user gets a fresh ticket, generated from a
seed derived from their identifier, so every run is reproducible and no two users share a ticket.
The facts behind each ticket go to the answer key (policy.decide); only the message goes to the agent.
"""
import random

from policy import Facts

ITEMS = [
    ("2-person tent", "camping", (149, 399)),
    ("down sleeping bag", "camping", (89, 289)),
    ("trekking poles", "hiking", (39, 129)),
    ("rain jacket", "apparel", (79, 249)),
    ("hiking boots", "footwear", (99, 229)),
    ("trail running shoes", "footwear", (89, 179)),
    ("GPS watch", "electronics", (149, 449)),
    ("headlamp", "electronics", (24, 79)),
    ("satellite messenger", "electronics", (199, 399)),
    ("solar power bank", "electronics", (39, 119)),
    ("backpacking stove", "camping", (45, 139)),
    ("insulated jacket", "apparel", (119, 329)),
]
SHIPPING = [0.0, 5.99, 8.5, 12.0, 14.95]

OPEN = ["Hi,", "Hello,", "Hey there,", "Hi team,", "Good morning,", ""]
CLOSE = ["Thanks!", "What can you do?", "Can I get my money back?", "Please let me know.", "Thanks for your help.", ""]


def _when(days, rng):
    if days == 0:
        return "It was delivered today."
    if days == 1:
        return "It was delivered yesterday."
    if rng.random() < 0.5:
        return f"It was delivered {days} days ago."
    weeks, rest = divmod(days, 7)
    if rest == 0 and weeks > 1:
        return f"It arrived exactly {weeks} weeks ago."
    return f"The package showed up {days} days ago."


def _condition(f, rng):
    if f.defective:
        return rng.choice([
            "When I opened it, it was damaged.",
            "It stopped working on the second day.",
            "It arrived with a broken part.",
            "One seam was torn when it arrived.",
        ])
    return {
        "unopened": rng.choice(["It's still sealed in the box.", "I never opened it.", "Tags are still on, never opened."]),
        "opened": rng.choice(["I opened the box to look at it but never used it.", "I took it out of the packaging to look at it, then put it back."]),
        "used": rng.choice(["I took it on one weekend trip.", "I wore it on a couple of hikes.", "I used it once and washed it."]),
    }[f.condition]


def make(seed: str):
    rng = random.Random(seed)
    item, category, (lo, hi) = rng.choice(ITEMS)
    price = round(rng.randint(lo, hi) - rng.choice([0.01, 0.05, 0.0]), 2)
    shipping = rng.choice(SHIPPING)
    roll = rng.random()
    defective = roll < 0.14
    final_sale = (not defective) and rng.random() < 0.12
    gift = (not defective) and rng.random() < 0.15
    condition = rng.choices(["unopened", "opened", "used"], weights=[5, 4, 2])[0]
    days = rng.choice([rng.randint(1, 30), rng.randint(25, 35), rng.randint(31, 60), rng.randint(55, 95), rng.randint(85, 120)])
    f = Facts(item, category, float(price), float(shipping), days, condition, defective, final_sale, gift)

    who = "My aunt sent me this as a gift." if gift else rng.choice(["I bought this", "I ordered this", "I purchased this"]) + f" for ${price:.2f}" + (f" plus ${shipping:.2f} shipping." if shipping else " with free shipping.")
    if gift:
        who += f" The receipt in the box says ${price:.2f}" + (f", shipping ${shipping:.2f}." if shipping else ".")
    sale = " It was in the clearance section marked final sale." if final_sale else (" I got it on a promotion." if rng.random() < 0.15 else "")
    parts = [rng.choice(OPEN), f"I'd like to return my {item}.", who + sale, _when(days, rng), _condition(f, rng), rng.choice(CLOSE)]
    message = " ".join(p for p in parts if p).strip()
    return f, message
