"""
Synthetic Data Generator for the Daily Labour Margin Service.

Generates realistic construction operational data based on patterns
observed in a UK construction subcontractor (anonymised).

Parameters are configurable but defaults mirror real-world patterns:
- 15 sites over 8 months
- 60-80 workers across multiple roles
- Shift patterns: 10-hour days, Mon-Fri standard, some Saturday
- Pay rates £16-28/hr with 2-3 rate changes over the period
- Charge-out rates: pay rate + 15-30% markup
- Overtime: Sat 1.5x, Sun 2.0x, Night 1.25x
- Allowances: travel £15-25/day, lodge £30-45/day on remote sites

Usage:
    python scripts/generate_data.py
    python scripts/generate_data.py --output data/synthetic --seed 42
"""

import argparse
import os
import random
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pandas as pd


# Configuration

ROLES = [
    ("Scaffolder", 20.00, 28.00),
    ("Insulation Engineer", 18.00, 25.00),
    ("Labourer", 16.00, 20.00),
    ("Supervisor", 24.00, 30.00),
    ("Skilled Tradesperson", 19.00, 26.00),
]

SITE_NAMES = [
    "Riverside Office Complex", "Northern Distribution Centre",
    "City Hospital Extension", "Harbour View Apartments",
    "Motorway Bridge Repair", "Tech Campus Phase 2",
    "Airport Terminal Works", "Rail Depot Upgrade",
    "Shopping Centre Refit", "University Science Block",
    "Waterfront Hotel Build", "Industrial Estate Unit 7",
    "School Expansion Project", "Council Housing Block C",
    "Energy Plant Maintenance",
]

CLIENT_NAMES = [
    "Meridian Construction", "Atlas Building Group", "Northfield Contractors",
    "Centurion Projects", "Pinnacle Developments", "Summit Civil Engineering",
    "Vanguard Infrastructure", "Sterling Build Co",
]

ALLOWANCE_TYPES = {
    "travel": (15.00, 25.00),
    "lodge": (30.00, 45.00),
    "bonus": (10.00, 20.00),
}

# Which sites are "remote" (get lodge allowances)
REMOTE_SITE_INDICES = {2, 4, 7, 10, 14}

# Overtime multipliers
OVERTIME_MULTIPLIERS = {
    "weekday": 1.0,
    "saturday": 1.5,
    "sunday": 2.0,
    "night": 1.25,
}

START_DATE = date(2025, 9, 1)
END_DATE = date(2026, 4, 30)


def round_money(val: float) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# Generators

def generate_sites(n: int = 15) -> pd.DataFrame:
    """Generate site records."""
    rows = []
    for i in range(n):
        rows.append({
            "site_id": f"SITE-{i + 1:03d}",
            "site_name": SITE_NAMES[i] if i < len(SITE_NAMES) else f"Site {i + 1}",
            "client_name": random.choice(CLIENT_NAMES),
            "location": random.choice(["London", "Manchester", "Leeds", "Birmingham", "Bristol", "Newcastle", "Glasgow", "Edinburgh"]),
            "is_active": True,
        })
    return pd.DataFrame(rows)


def generate_workers(n: int = 70) -> pd.DataFrame:
    """Generate worker records with assigned roles."""
    first_names = ["James", "John", "David", "Michael", "Robert", "Thomas", "Daniel", "Paul",
                   "Mark", "Andrew", "Chris", "Steven", "Peter", "Alan", "Ian", "Kevin",
                   "Gary", "Neil", "Craig", "Ryan", "Adam", "Lee", "Scott", "Martin",
                   "Liam", "Tomas", "Rokas", "Mantas", "Darius", "Arturas",
                   "Mindaugas", "Edgaras", "Pierre", "Jean", "Antoine", "Romain"]
    last_names = ["Smith", "Jones", "Williams", "Brown", "Taylor", "Wilson", "Davies",
                  "Evans", "Thomas", "Roberts", "Walker", "Wright", "Clarke", "Hall",
                  "Green", "Baker", "Hill", "Campbell", "Murray", "Kelly",
                  "Kazlauskas", "Jonaitis", "Paulauskas", "Stankevicius",
                  "Dubois", "Martin", "Bernard", "Moreau", "Laurent", "Petit"]

    rows = []
    for i in range(n):
        role_name, _, _ = random.choice(ROLES)
        rows.append({
            "worker_id": f"WRK-{i + 1:04d}",
            "first_name": random.choice(first_names),
            "last_name": random.choice(last_names),
            "role": role_name,
            "email": None,
            "is_active": True,
        })
    return pd.DataFrame(rows)


def generate_worker_site_assignments(
    workers_df: pd.DataFrame,
    sites_df: pd.DataFrame,
) -> list[dict]:
    """
    Assign workers to sites across the period.
    Some workers move sites mid-period (roughly 20%).
    Returns a list of {worker_id, site_id, role, start_date, end_date}.
    """
    assignments = []
    site_ids = sites_df["site_id"].tolist()

    for _, worker in workers_df.iterrows():
        primary_site = random.choice(site_ids)

        if random.random() < 0.20:
            # Worker moves site mid-period
            switch_date = START_DATE + timedelta(
                days=random.randint(60, (END_DATE - START_DATE).days - 60)
            )
            second_site = random.choice([s for s in site_ids if s != primary_site])

            assignments.append({
                "worker_id": worker["worker_id"],
                "site_id": primary_site,
                "role": worker["role"],
                "start_date": START_DATE,
                "end_date": switch_date - timedelta(days=1),
            })
            assignments.append({
                "worker_id": worker["worker_id"],
                "site_id": second_site,
                "role": worker["role"],
                "start_date": switch_date,
                "end_date": END_DATE,
            })
        else:
            assignments.append({
                "worker_id": worker["worker_id"],
                "site_id": primary_site,
                "role": worker["role"],
                "start_date": START_DATE,
                "end_date": END_DATE,
            })

    return assignments


def generate_pay_rates(
    assignments: list[dict],
) -> pd.DataFrame:
    """
    Generate temporal pay rates. Each worker gets an initial rate,
    and roughly 40% get a rate change mid-period (some backdated).
    """
    rows = []
    rate_id = 1

    role_ranges = {name: (lo, hi) for name, lo, hi in ROLES}

    for asg in assignments:
        role = asg["role"]
        lo, hi = role_ranges[role]
        initial_rate = round(random.uniform(lo, hi), 2)

        if random.random() < 0.40:
            # Rate change mid-assignment
            change_date = asg["start_date"] + timedelta(
                days=random.randint(30, max(31, (asg["end_date"] - asg["start_date"]).days - 30))
            )
            # Some changes are backdated by 1-2 weeks
            if random.random() < 0.25:
                change_date = change_date - timedelta(days=random.randint(7, 14))

            new_rate = round(initial_rate + random.uniform(0.50, 2.50), 2)

            rows.append({
                "rate_id": rate_id,
                "worker_id": asg["worker_id"],
                "role": role,
                "site_id": asg["site_id"],
                "hourly_rate": initial_rate,
                "currency": "GBP",
                "valid_from": asg["start_date"],
                "valid_to": change_date - timedelta(days=1),
            })
            rate_id += 1
            rows.append({
                "rate_id": rate_id,
                "worker_id": asg["worker_id"],
                "role": role,
                "site_id": asg["site_id"],
                "hourly_rate": new_rate,
                "currency": "GBP",
                "valid_from": change_date,
                "valid_to": asg["end_date"],
            })
            rate_id += 1
        else:
            rows.append({
                "rate_id": rate_id,
                "worker_id": asg["worker_id"],
                "role": role,
                "site_id": asg["site_id"],
                "hourly_rate": initial_rate,
                "currency": "GBP",
                "valid_from": asg["start_date"],
                "valid_to": asg["end_date"],
            })
            rate_id += 1

    return pd.DataFrame(rows)


def generate_charge_rates(
    sites_df: pd.DataFrame,
    pay_rates_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Generate charge-out rates per role per site.
    Markup is 15-30% over the average pay rate for that role on that site.
    Some sites get a rate renegotiation mid-period.
    """
    rows = []
    rate_id = 1

    # Get unique site-role combos from pay rates
    combos = pay_rates_df.groupby(["site_id", "role"])["hourly_rate"].mean().reset_index()

    for _, combo in combos.iterrows():
        site = sites_df[sites_df["site_id"] == combo["site_id"]].iloc[0]
        avg_pay = float(combo["hourly_rate"])
        markup = random.uniform(1.15, 1.30)
        charge = round(avg_pay * markup, 2)

        if random.random() < 0.25:
            # Rate renegotiation mid-period
            change_date = START_DATE + timedelta(
                days=random.randint(90, (END_DATE - START_DATE).days - 30)
            )
            new_charge = round(charge * random.uniform(1.02, 1.08), 2)

            rows.append({
                "rate_id": rate_id,
                "client_name": site["client_name"],
                "role": combo["role"],
                "site_id": combo["site_id"],
                "hourly_rate": charge,
                "currency": "GBP",
                "valid_from": START_DATE,
                "valid_to": change_date - timedelta(days=1),
            })
            rate_id += 1
            rows.append({
                "rate_id": rate_id,
                "client_name": site["client_name"],
                "role": combo["role"],
                "site_id": combo["site_id"],
                "hourly_rate": new_charge,
                "currency": "GBP",
                "valid_from": change_date,
                "valid_to": END_DATE,
            })
            rate_id += 1
        else:
            rows.append({
                "rate_id": rate_id,
                "client_name": site["client_name"],
                "role": combo["role"],
                "site_id": combo["site_id"],
                "hourly_rate": charge,
                "currency": "GBP",
                "valid_from": START_DATE,
                "valid_to": END_DATE,
            })
            rate_id += 1

    return pd.DataFrame(rows)


def generate_overtime_rules(sites_df: pd.DataFrame) -> pd.DataFrame:
    """Generate overtime multiplier rules per site."""
    rows = []
    rule_id = 1

    for _, site in sites_df.iterrows():
        for day_type, multiplier in OVERTIME_MULTIPLIERS.items():
            # Add slight variation per site
            if day_type != "weekday":
                mult = round(multiplier + random.uniform(-0.1, 0.1), 2)
                mult = max(1.0, mult)
            else:
                mult = 1.0

            rows.append({
                "rule_id": rule_id,
                "site_id": site["site_id"],
                "role": None,  # applies to all roles
                "day_type": day_type,
                "multiplier": mult,
                "valid_from": START_DATE,
                "valid_to": END_DATE,
            })
            rule_id += 1

    return pd.DataFrame(rows)


def generate_allowances(sites_df: pd.DataFrame) -> pd.DataFrame:
    """
    Generate allowances per site.
    All sites get travel. Remote sites also get lodge.
    Some sites get a bonus allowance.
    """
    rows = []
    allow_id = 1

    for i, (_, site) in enumerate(sites_df.iterrows()):
        # Travel (all sites)
        lo, hi = ALLOWANCE_TYPES["travel"]
        rows.append({
            "allowance_id": allow_id,
            "site_id": site["site_id"],
            "role": None,
            "allowance_type": "travel",
            "daily_amount": round(random.uniform(lo, hi), 2),
            "currency": "GBP",
            "valid_from": START_DATE,
            "valid_to": END_DATE,
        })
        allow_id += 1

        # Lodge (remote sites only)
        if i in REMOTE_SITE_INDICES:
            lo, hi = ALLOWANCE_TYPES["lodge"]
            rows.append({
                "allowance_id": allow_id,
                "site_id": site["site_id"],
                "role": None,
                "allowance_type": "lodge",
                "daily_amount": round(random.uniform(lo, hi), 2),
                "currency": "GBP",
                "valid_from": START_DATE,
                "valid_to": END_DATE,
            })
            allow_id += 1

        # Bonus (~30% of sites)
        if random.random() < 0.30:
            lo, hi = ALLOWANCE_TYPES["bonus"]
            rows.append({
                "allowance_id": allow_id,
                "site_id": site["site_id"],
                "role": None,
                "allowance_type": "bonus",
                "daily_amount": round(random.uniform(lo, hi), 2),
                "currency": "GBP",
                "valid_from": START_DATE,
                "valid_to": END_DATE,
            })
            allow_id += 1

    return pd.DataFrame(rows)


def generate_timesheets(assignments: list[dict]) -> pd.DataFrame:
    """
    Generate daily timesheet entries for each worker-site assignment.

    Patterns:
    - Mon-Fri: 10-hour days (standard), occasional 8 or 11
    - Saturday: ~40% of workers work, 8 hours
    - Sunday: ~10% of workers work, 6-8 hours
    - No work on Christmas week or bank holidays
    - Some random absences (sick days, ~5%)
    """
    rows = []
    ts_id = 1

    # Simple bank holidays / shutdown periods
    shutdown_dates = set()
    # Christmas 2025
    for d in range(22, 32):
        try:
            shutdown_dates.add(date(2025, 12, d))
        except ValueError:
            pass
    for d in range(1, 5):
        shutdown_dates.add(date(2026, 1, d))

    for asg in assignments:
        current = asg["start_date"]
        end = asg["end_date"]

        while current <= end:
            dow = current.weekday()  # 0=Mon, 6=Sun

            if current in shutdown_dates:
                current += timedelta(days=1)
                continue

            # Sick day / absence (~5%)
            if random.random() < 0.05:
                current += timedelta(days=1)
                continue

            if dow < 5:
                # Weekday: standard 10hr day with some variation
                hours = random.choice([10, 10, 10, 10, 10, 10, 8, 11, 10.5, 9.5])
                shift_type = "weekday"
            elif dow == 5:
                # Saturday: ~40% chance of working
                if random.random() < 0.40:
                    hours = random.choice([8, 8, 8, 7, 9])
                    shift_type = "saturday"
                else:
                    current += timedelta(days=1)
                    continue
            else:
                # Sunday: ~10% chance
                if random.random() < 0.10:
                    hours = random.choice([6, 7, 8])
                    shift_type = "sunday"
                else:
                    current += timedelta(days=1)
                    continue

            rows.append({
                "timesheet_id": ts_id,
                "worker_id": asg["worker_id"],
                "site_id": asg["site_id"],
                "work_date": current,
                "hours_worked": hours,
                "shift_type": shift_type,
            })
            ts_id += 1
            current += timedelta(days=1)

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Generate synthetic construction data")
    parser.add_argument("--output", default="data/synthetic", help="Output directory")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    parser.add_argument("--num-sites", type=int, default=15)
    parser.add_argument("--num-workers", type=int, default=70)
    args = parser.parse_args()

    random.seed(args.seed)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)

    print(f"Generating data with seed={args.seed}...")

    # Generate in dependency order
    sites = generate_sites(args.num_sites)
    workers = generate_workers(args.num_workers)
    assignments = generate_worker_site_assignments(workers, sites)
    pay_rates = generate_pay_rates(assignments)
    charge_rates = generate_charge_rates(sites, pay_rates)
    overtime_rules = generate_overtime_rules(sites)
    allowances = generate_allowances(sites)
    timesheets = generate_timesheets(assignments)

    # Save CSVs
    datasets = {
        "sites": sites,
        "workers": workers,
        "pay_rates": pay_rates,
        "charge_rates": charge_rates,
        "overtime_rules": overtime_rules,
        "allowances": allowances,
        "timesheets": timesheets,
    }

    for name, df in datasets.items():
        path = out / f"{name}.csv"
        df.to_csv(path, index=False)
        print(f"  {name}: {len(df)} rows -> {path}")

    # Summary stats
    print(f"\n--- Summary ---")
    print(f"Sites: {len(sites)}")
    print(f"Workers: {len(workers)}")
    print(f"Assignments: {len(assignments)} (including {sum(1 for a in assignments if a['start_date'] != START_DATE)} site transfers)")
    print(f"Pay rate records: {len(pay_rates)} (temporal: multiple per worker if rate changed)")
    print(f"Charge rate records: {len(charge_rates)}")
    print(f"Overtime rules: {len(overtime_rules)}")
    print(f"Allowances: {len(allowances)}")
    print(f"Timesheet entries: {len(timesheets)}")
    print(f"Date range: {START_DATE} to {END_DATE} ({(END_DATE - START_DATE).days} days)")

    # Quick data quality stats
    rate_changes = pay_rates.groupby("worker_id").size()
    workers_with_changes = (rate_changes > 1).sum()
    print(f"Workers with rate changes: {workers_with_changes}/{len(workers)} ({workers_with_changes/len(workers)*100:.0f}%)")

    sat_count = len(timesheets[timesheets["shift_type"] == "saturday"])
    sun_count = len(timesheets[timesheets["shift_type"] == "sunday"])
    print(f"Saturday shifts: {sat_count}, Sunday shifts: {sun_count}")


if __name__ == "__main__":
    main()
