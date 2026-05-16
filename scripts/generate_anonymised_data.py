"""
Generate a second dataset based on structural patterns from industry experience.

This is separate from generate_data.py. It produces a smaller, denser dataset
with different structural characteristics:
  - 3 sites, 2 months (Feb-Mar 2026)
  - ~30 workers per site (dense sites, unlike the sparse synthetic set)
  - Rates mostly fixed from project start (clients set the rate and stick to it)
  - Only ~15% of workers get a rate bump during the period (training or performance)
  - No backdated changes
  - Saturday work ~40% of workers, Sunday ~5%
  - Lodge allowance only on 1 of 3 sites (remote, >50 miles)
  - Travel allowance on all sites

Run with:
    python scripts/generate_anonymised_data.py
    python scripts/generate_anonymised_data.py --output data/anonymised --seed 123
"""

import argparse
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd


ROLES = [
    ("Scaffolder", 20.00, 28.00),
    ("Insulation Engineer", 18.00, 25.00),
    ("Labourer", 16.00, 20.00),
    ("Supervisor", 24.00, 30.00),
    ("Skilled Tradesperson", 19.00, 26.00),
]

SITE_NAMES = [
    "Project Alpha",
    "Project Beta",
    "Project Gamma",
]

CLIENT_NAMES = [
    "Redwood Contracting",
    "Ironbridge Build",
    "Keystone Projects",
]

# Which site is the remote one (gets lodge allowance). Index into SITE_NAMES.
REMOTE_SITE_INDEX = 1  # Project Beta

OVERTIME_MULTIPLIERS = {
    "weekday": 1.0,
    "saturday": 1.5,
    "sunday": 2.0,
    "night": 1.25,
}

START_DATE = date(2026, 2, 2)
END_DATE = date(2026, 3, 27)


def generate_sites():
    rows = []
    for i, name in enumerate(SITE_NAMES):
        rows.append({
            "site_id": f"SITE-A{i + 1:03d}",
            "site_name": name,
            "client_name": CLIENT_NAMES[i],
            "location": random.choice(["Sheffield", "Nottingham", "Hull", "Coventry", "Derby"]),
            "is_active": True,
        })
    return pd.DataFrame(rows)


def generate_workers(n_per_site, site_ids):
    first_names = [
        "Owen", "Jacob", "Nathan", "Aaron", "Stuart", "Colin", "Nigel", "Keith",
        "Derek", "Wayne", "Simon", "Trevor", "Barry", "Graham", "Malcolm", "Philip",
        "Eamonn", "Declan", "Sean", "Niall", "Gregory", "Vincent", "Leonard",
        "Tadeusz", "Grzegorz", "Jakub", "Pawel", "Krzysztof", "Marek", "Tomasz",
        "Lukasz", "Michal", "Ewa", "Laurent", "Marc",
    ]
    last_names = [
        "Whitmore", "Bancroft", "Thornton", "Ashford", "Hemsworth", "Carlisle",
        "Pendleton", "Harcourt", "Kilbride", "Radcliffe", "Westbrook", "Linford",
        "Gallagher", "Doherty", "Finnegan", "Mulligan", "Nowak", "Kowalski",
        "Wojcik", "Kaminski", "Zielinski", "Szymanski", "Dabrowski", "Lefevre",
        "Rousseau", "Garnier",
    ]

    rows = []
    worker_counter = 1
    for site_id in site_ids:
        for _ in range(n_per_site):
            role_name, _, _ = random.choice(ROLES)
            rows.append({
                "worker_id": f"WRK-A{worker_counter:04d}",
                "first_name": random.choice(first_names),
                "last_name": random.choice(last_names),
                "role": role_name,
                "email": None,
                "is_active": True,
                "_assigned_site": site_id,  # helper, dropped before saving
            })
            worker_counter += 1
    return pd.DataFrame(rows)


def generate_pay_rates(workers_df):
    """
    Most workers get a single rate for the whole period. About 15% get a
    rate bump partway through (training completion or good performance).
    No backdating, no overlaps.
    """
    rows = []
    rate_id = 1
    role_ranges = {name: (lo, hi) for name, lo, hi in ROLES}

    for _, worker in workers_df.iterrows():
        role = worker["role"]
        lo, hi = role_ranges[role]
        initial_rate = round(random.uniform(lo, hi), 2)
        site_id = worker["_assigned_site"]

        if random.random() < 0.15:
            # One forward-dated rate change
            change_day_offset = random.randint(20, (END_DATE - START_DATE).days - 10)
            change_date = START_DATE + timedelta(days=change_day_offset)
            bump = round(random.uniform(0.75, 2.00), 2)
            new_rate = round(initial_rate + bump, 2)

            rows.append({
                "rate_id": rate_id,
                "worker_id": worker["worker_id"],
                "role": role,
                "site_id": site_id,
                "hourly_rate": initial_rate,
                "currency": "GBP",
                "valid_from": START_DATE,
                "valid_to": change_date - timedelta(days=1),
            })
            rate_id += 1
            rows.append({
                "rate_id": rate_id,
                "worker_id": worker["worker_id"],
                "role": role,
                "site_id": site_id,
                "hourly_rate": new_rate,
                "currency": "GBP",
                "valid_from": change_date,
                "valid_to": END_DATE,
            })
            rate_id += 1
        else:
            rows.append({
                "rate_id": rate_id,
                "worker_id": worker["worker_id"],
                "role": role,
                "site_id": site_id,
                "hourly_rate": initial_rate,
                "currency": "GBP",
                "valid_from": START_DATE,
                "valid_to": END_DATE,
            })
            rate_id += 1

    return pd.DataFrame(rows)


def generate_charge_rates(sites_df, pay_rates_df):
    """
    Fixed from the start of the project, no changes. Markup of 18 to 28%
    on the average pay rate for that role and site.
    """
    rows = []
    rate_id = 1
    combos = pay_rates_df.groupby(["site_id", "role"])["hourly_rate"].mean().reset_index()

    for _, combo in combos.iterrows():
        site = sites_df[sites_df["site_id"] == combo["site_id"]].iloc[0]
        avg_pay = float(combo["hourly_rate"])
        markup = random.uniform(1.18, 1.28)
        charge = round(avg_pay * markup, 2)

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


def generate_overtime_rules(sites_df):
    rows = []
    rule_id = 1
    for _, site in sites_df.iterrows():
        for day_type, multiplier in OVERTIME_MULTIPLIERS.items():
            rows.append({
                "rule_id": rule_id,
                "site_id": site["site_id"],
                "role": None,
                "day_type": day_type,
                "multiplier": multiplier,
                "valid_from": START_DATE,
                "valid_to": END_DATE,
            })
            rule_id += 1
    return pd.DataFrame(rows)


def generate_allowances(sites_df):
    """
    Travel on all sites. Lodge only on the remote site (Project Beta).
    """
    rows = []
    allow_id = 1
    for i, (_, site) in enumerate(sites_df.iterrows()):
        # Travel on all sites
        rows.append({
            "allowance_id": allow_id,
            "site_id": site["site_id"],
            "role": None,
            "allowance_type": "travel",
            "daily_amount": round(random.uniform(18.00, 25.00), 2),
            "currency": "GBP",
            "valid_from": START_DATE,
            "valid_to": END_DATE,
        })
        allow_id += 1

        if i == REMOTE_SITE_INDEX:
            # Lodge only on the remote site
            rows.append({
                "allowance_id": allow_id,
                "site_id": site["site_id"],
                "role": None,
                "allowance_type": "lodge",
                "daily_amount": round(random.uniform(35.00, 45.00), 2),
                "currency": "GBP",
                "valid_from": START_DATE,
                "valid_to": END_DATE,
            })
            allow_id += 1

    return pd.DataFrame(rows)


def generate_timesheets(workers_df):
    """
    Mon-Fri 10 hour days. Saturdays ~40% of workers. Sundays ~5%. 5% absence.
    """
    rows = []
    ts_id = 1

    for _, worker in workers_df.iterrows():
        worker_id = worker["worker_id"]
        site_id = worker["_assigned_site"]
        current = START_DATE

        while current <= END_DATE:
            dow = current.weekday()

            # 5% absence
            if random.random() < 0.05:
                current += timedelta(days=1)
                continue

            if dow < 5:
                hours = random.choice([10, 10, 10, 10, 10, 9.5, 10.5, 8, 11])
                shift_type = "weekday"
            elif dow == 5:
                if random.random() < 0.40:
                    hours = random.choice([8, 8, 8, 7, 9])
                    shift_type = "saturday"
                else:
                    current += timedelta(days=1)
                    continue
            else:
                if random.random() < 0.05:
                    hours = random.choice([6, 7, 8])
                    shift_type = "sunday"
                else:
                    current += timedelta(days=1)
                    continue

            rows.append({
                "timesheet_id": ts_id,
                "worker_id": worker_id,
                "site_id": site_id,
                "work_date": current,
                "hours_worked": hours,
                "shift_type": shift_type,
            })
            ts_id += 1
            current += timedelta(days=1)

    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Generate anonymised second dataset")
    parser.add_argument("--output", default="data/anonymised", help="Output directory")
    parser.add_argument("--seed", type=int, default=123, help="Random seed")
    parser.add_argument("--workers-per-site", type=int, default=30)
    args = parser.parse_args()

    random.seed(args.seed)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)

    print(f"Generating anonymised data with seed={args.seed}...")

    sites = generate_sites()
    workers = generate_workers(args.workers_per_site, sites["site_id"].tolist())
    pay_rates = generate_pay_rates(workers)
    charge_rates = generate_charge_rates(sites, pay_rates)
    overtime_rules = generate_overtime_rules(sites)
    allowances = generate_allowances(sites)
    timesheets = generate_timesheets(workers)

    # Drop the helper column before saving
    workers_out = workers.drop(columns=["_assigned_site"])

    datasets = {
        "sites": sites,
        "workers": workers_out,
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

    print()
    print("--- Summary ---")
    print(f"Sites: {len(sites)}")
    print(f"Workers: {len(workers)}")
    print(f"Pay rate records: {len(pay_rates)}")
    workers_with_bump = (pay_rates.groupby("worker_id").size() > 1).sum()
    print(f"  Workers with a mid-period rate bump: {workers_with_bump}/{len(workers)}")
    print(f"Charge rates: {len(charge_rates)}")
    print(f"Overtime rules: {len(overtime_rules)}")
    print(f"Allowances: {len(allowances)}")
    print(f"  Lodge allowances: {len(allowances[allowances['allowance_type'] == 'lodge'])}")
    print(f"Timesheet entries: {len(timesheets)}")
    sat_count = len(timesheets[timesheets["shift_type"] == "saturday"])
    sun_count = len(timesheets[timesheets["shift_type"] == "sunday"])
    print(f"  Saturday shifts: {sat_count}")
    print(f"  Sunday shifts: {sun_count}")
    print(f"Date range: {START_DATE} to {END_DATE}")


if __name__ == "__main__":
    main()
