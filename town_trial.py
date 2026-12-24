"""Build paired 30-day forecasts for offline inspection, without a server."""

import argparse
import json
from pathlib import Path

from payday import DAYS
from town import ROUTES, Town


TEMPLATE = Path(__file__).with_name("templates") / "town.html"
MARKER = "<!-- Skyrim Industry | Town comparison -->"


def compare(title, question, day, first, second, *, route="local"):
    return dict(title=title, question=question, day=day, route=route,
                choices=[dict(label=label, options=options) for label, options in (first, second)])


LATE = dict(action="recall", hour=57)
ON_TIME = dict(action="recall", hour=56)
EARLY = dict(action="recall", hour=7)
RELIEF = dict(loan=280, action="citadel", hour=22)

TRIALS = (
    compare("The second payday",
            "The mill repays its loan at 09:00 on day three. The mine works just one day "
            "before wages fall due again. Would you risk your own coin to cover the gap?", 5,
            ("Keep your cash", LATE), ("Advance missing wages", dict(LATE, advance=True))),
    compare("An hour too late",
            "Recall the mill’s 300 coins on day three. The crew arrives at 08:00. "
            "How many iron sales can the mine make before the next payday?", 3,
            ("Recall at 09:00", LATE), ("Recall at 08:00", ON_TIME)),
    compare("Cheap iron",
            "The mill pays in time on day three. Compare the mine’s day-four sale with and "
            "without wagons. Can a lower bid put the next shift at risk?", 4,
            ("Let prices settle", ON_TIME), ("Cover a wage gap", dict(ON_TIME, advance=True)),
            route="wagon"),
    compare("A single coin",
            "The mill wants a loan. The vault holds 510 and the mine needs 400. "
            "What happens to the branch when it pays out its last coin?", 1,
            ("Lend 111", dict(loan=111)), ("Lend 110", dict(loan=110))),
    compare("The relief wagon",
            "Citadel sends 195 coins while the mill holds a 280 loan. The cave pays its staff "
            "overnight. How much of the shipment must reach the vault by day two?", 2,
            ("Lose 16 in transit", dict(RELIEF, loss=16)),
            ("Lose 15 in transit", dict(RELIEF, loss=15))),
    compare("The cost of banking",
            "The mill repays before the first shift. Staffing costs 10 a day. "
            "Try a 40-coin fee on surplus mine receipts every four days. Who bears the cost?", 17,
            ("Waive the fee", EARLY), ("Charge from surplus", dict(EARLY, service=40))),
    compare("A broken promise",
            "You offer to cover a wage gap. The mine repays only from new sales. "
            "What happens to your purse if the road stays closed from day five?", 5,
            ("Road open", dict(LATE, advance=True)),
            ("Halt mine deliveries", dict(LATE, advance=True, halt_days=list(range(5, 31))))),
)


def forecast(options, route):
    run = Town(**options, route=route)
    run.advance_to(DAYS * 24)
    result = run.report()
    rows = []
    received = fees = 0
    for day in result["daily"]:
        n = day["day"]
        sale = run.ledger.event(f"payday:mine:{n}")
        refund = run.ledger.event(f"town:refund:{n}")
        service = run.ledger.event(f"bank:service:{n}")
        if service and service["transfers"]:
            fees += service["transfers"][0][3]
        received += day["sold"] + day.get("rival_sold", 0)
        rows.append(dict(day, total=received, receipts=sale["transfers"][1][3] if sale else 0,
                         refunded=refund["transfers"][0][3] if refund else 0, fees=fees))
    return dict(days=rows, equity=result["equity"], purse=result["player_cash"],
                imports=result["imports"], rival=result["rival_sold"], paid=result["crew_paid_days"],
                debt=result["advance_due"], advanced=result["advanced"], repaid=result["repaid"],
                swords=result["buyer_swords"], late=result["backlog"])


def comparisons():
    trials = []
    for trial in TRIALS:
        pairs = {route: [forecast(c["options"], route) for c in trial["choices"]] for route in ROUTES}
        trials.append(dict(trial, pairs=pairs))
    return dict(evidence="synthetic", trials=trials)


def render(data):
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=True).replace("<", r"\u003c")
    return TEMPLATE.read_text(encoding="utf-8").replace("<!-- DATA -->", payload)


def write_report(destination):
    if destination.suffix.lower() != ".html" or destination.is_symlink():
        raise ValueError("choose a regular HTML output file")
    if destination.exists():
        with destination.open(encoding="utf-8") as source:
            if MARKER not in source.read(150):
                raise ValueError("refusing to replace an unrelated file")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(render(comparisons()), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, default=Path("build/Town.html"))
    args = parser.parse_args()
    try:
        write_report(args.html)
    except (OSError, ValueError) as error:
        parser.error(str(error) if isinstance(error, ValueError) else "could not save local report")
    print(f"Created {args.html}")
