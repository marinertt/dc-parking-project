"""Translate DDOT sign types into CDS-aligned rule attributes and map labels."""

import re, json

VERSION = "dc-sign-classification-v1"
CDS_ACTIVITIES = {
    "parking",
    "no parking",
    "loading",
    "no loading",
    "unloading",
    "no unloading",
    "stopping",
    "no stopping",
    "travel",
    "no travel",
}
CATEGORY_ROWS = [
    ("no_stopping", "No stopping", "#67000d"),
    ("no_standing", "No standing / no parking", "#a50f15"),
    ("no_parking", "No parking", "#ef3b2c"),
    ("no_loading", "Loading prohibited", "#8c510a"),
    ("bike_lane", "Bike-lane restriction", "#36932f"),
    ("residential_permit", "Residential permit exception (RPP)", "#7b3294"),
    ("residents_only", "Residents only (ROP)", "#b05c9f"),
    ("paid_parking", "Paid parking", "#1b9e77"),
    ("time_limited", "Time-limited parking", "#008b8b"),
    ("accessible", "Accessible / disability permit", "#2166ac"),
    ("government", "Government / official vehicles", "#253494"),
    ("diplomatic", "Diplomatic / embassy", "#6a51a3"),
    ("reserved", "Other reserved / permit parking", "#756bb1"),
    ("vehicle_specific", "Vehicle-specific / special use", "#807d3a"),
    ("loading", "Goods loading / unloading", "#e66101"),
    ("pickup_dropoff", "Passenger pickup / drop-off / valet", "#d99b00"),
    ("bus_zone", "Bus / shuttle / school-bus zone", "#017d8d"),
    ("street_sweeping", "Street sweeping", "#9c8500"),
    ("snow_emergency", "Snow emergency", "#4393c3"),
    ("special_event", "Event-related restriction", "#dd1c77"),
    ("emergency_restriction", "Emergency / special placard", "#ce1256"),
    ("parking_instructions", "Parking arrangement / instructions", "#6b7b83"),
    ("mixed_rules", "Combined rule sign — review", "#b35382"),
    ("unresolved", "Unresolved classification", "#767676"),
]
CATEGORIES = {
    key: dict(id=key, label=label, color=color) for key, label, color in CATEGORY_ROWS
}


def clean(value):
    return str(value or "").strip()


def guid(value):
    return clean(value).strip("{}").upper()


def limit_minutes(text):
    found = re.findall(
        r"\b(\d+(?:\.\d+)?)\s*(MINUTES?|MINS?|HOURS?|HRS?)\b", text, re.I
    )
    values = {
        float(n) * (60 if unit.lower().startswith("h") else 1) for n, unit in found
    }
    return next(iter(values)) if len(values) == 1 else None


def template(code, description, group):
    d = clean(description).upper()
    c = clean(code).upper()
    g = clean(group)
    flags = []
    classes = []
    conditions = []
    role = "rule"
    activity = None
    # Several source templates contain multiple time-dependent permissions/prohibitions.
    mixed = (
        (
            "NO STOPPING" in d
            and (
                "HOUR PARKING" in d
                or (
                    "NO PARKING" in d
                    and any(x in d for x in ["/", "DAYS, NO PARKING", "DAYS - ARROWS,"])
                )
            )
        )
        or ("NO STANDING OR PARKING ANYTIME / LIMITED" in d)
        or "COMBINED SIGN" in d
    )
    if mixed:
        category = "mixed_rules"
        flags.append("compound_sign_requires_policy_split")
    elif (
        not d
        or d in ["HC", "RESIDENTIAL", "P2P_RPP", "MBW PARKING ONLY"]
        or d.startswith("PM WTP")
        or d == "PM ADA"
    ):
        category = "unresolved"
        flags.append("ambiguous_template_abbreviation")
    elif "SNOW EMERGENCY" in d:
        category = "snow_emergency"
        activity = "no parking"
        conditions.append("snow emergency")
    elif "STREET SWEEPING" in d or "STREET CLEANING" in d:
        category = "street_sweeping"
        activity = "no parking"
        conditions.append("street sweeping")
    elif "LOADING PROHIBITED" in d:
        category = "no_loading"
        activity = "no loading"
        classes = ["dc_commercial_vehicle"]
    elif "DISABLED" in d or "HANDICAP" in d:
        category = "accessible"
        activity = "parking"
        classes = ["disabled_parking_permit"]
    elif "DIPLOMAT" in d or "EMBASSY" in d:
        category = "diplomatic"
        activity = "parking"
        classes = ["dc_diplomatic_vehicle"]
    elif any(
        x in d
        for x in [
            "GOVERNMENT",
            "DC GOV",
            "POLICE DEPARTMENT",
            "MPD VEHICLES",
            "SAA AUTHORIZED",
            "COUNCIL PARKING",
            "FEMS AND EMERGENCY",
        ]
    ):
        category = "government"
        activity = "parking"
        classes = ["dc_official_vehicle"]
    elif "GAME DAY" in d or "STADIUM" in d or "EVENT" in d:
        category = "special_event"
        activity = "parking" if "PAY TO PARK" in d else "no parking"
        conditions.append(
            "game days"
            if any(x in d for x in ["GAME", "STADIUM", "NATIONALS", "RFK"])
            else "special events"
        )
    elif "BUS" in d or "SHUTTLE" in d or "METRO ACCESS" in d:
        category = "bus_zone"
        conditions.append("bus_or_shuttle_specific")
        if "NO PARKING" in d:
            activity = "no parking"
        elif "LOADING" in d or "DROP" in d or "STOP" in d:
            activity = "stopping"
        else:
            flags.append("bus_use_details_required")
        if "SCHOOL" in d:
            conditions.append("school days")
    elif "BIKE LANE" in d:
        category = "bike_lane"
        activity = "no parking"
    elif g == "RPP" or ("ZONE PERMIT HOLDERS EXCEPTED" in d):
        category = "residential_permit"
        activity = "parking"
        conditions.append("resident_permit_duration_exception")
    elif g == "ROP" or "RESIDENT ONLY PARKING" in d:
        category = "residents_only"
        activity = "parking"
        classes = ["dc_resident_permit"]
    elif any(
        x in d
        for x in [
            "PICK-UP",
            "PICKUP",
            "DROP-OFF",
            "DROP OFF",
            "DROPOFF",
            "VALET",
            "TAXI",
            "LIMOUSINE",
            "HOTEL LOADING",
            "SHORT TERM PATIENT",
        ]
    ):
        category = "pickup_dropoff"
        activity = "stopping"
        conditions.append("passenger_loading")
    elif "LOADING" in d or "UNLOADING" in d:
        category = "loading"
        activity = (
            "unloading"
            if "UNLOADING" in d and "LOADING AND UNLOADING" not in d
            else "loading"
        )
        if "COMMERCIAL" in d:
            classes = ["dc_commercial_vehicle"]
        if "PERMIT OR PAY" in d:
            conditions.append("permit_or_payment")
    elif "EMERGENCY NO PARKING" in d:
        category = "emergency_restriction"
        activity = "no parking"
        conditions.append("special_placard_exception")
    elif any(
        x in d
        for x in [
            "MOTORCYCLE",
            "MOPED",
            "PLUGIN",
            "PLUG-IN",
            "CARSHARE",
            "BICYCLES",
            "VENDING",
            "VENDOR",
            "FARM VEHICLES",
        ]
    ):
        category = "vehicle_specific"
        conditions.append("vehicle_or_use_specific")
        activity = "parking" if "PARKING" in d and not d.startswith("NO ") else None
        flags.append("vehicle_specific_conditions_require_review")
    elif "NO STOPPING" in d:
        category = "no_stopping"
        activity = "no stopping"
    elif "NO STANDING" in d or ("STANDING" in d and d.startswith("NO ")):
        category = "no_standing"
        conditions.append("dc_no_standing")
        flags.append("local_no_standing_semantics_preserved")
    elif (
        "NO PARKING" in d or "INTERNATIONAL P (NO PARKING)" in d or d == "EX NO PARKING"
    ):
        category = "no_parking"
        activity = "no parking"
    elif (
        "PAY TO PARK" in d
        or "PAY PARKING" in d
        or ("PARKMOBILE" in d and "PARKING" in d)
    ):
        category = "paid_parking"
        activity = "parking"
    elif "RESERVED" in d or "PERMIT" in d:
        category = "reserved"
        activity = "parking"
        classes = ["dc_special_permit"]
    elif any(x in d for x in ["ANGLE PARKING", "PARK WITHIN LINE", "DO NOT BLOCK"]):
        category = "parking_instructions"
        role = "instruction"
        flags.append("instruction_does_not_establish_permission")
    elif g == "Timed" or limit_minutes(d) is not None or "TIME LIMITED" in d:
        category = "time_limited"
        activity = "parking"
    else:
        category = "unresolved"
        flags.append("unmapped_template")
    if "EXCEPTION" in d and ("PLAQUE" in c or g in ["RPP", "ROP"]):
        role = "modifier"
        activity = None
        flags.append("modifier_requires_parent_sign")
    if "EXCEPT" in d and category not in ["residential_permit", "residents_only"]:
        flags.append("exception_details_require_review")
    if "SCHOOL" in d and "school days" not in conditions:
        conditions.append("school days")
    if activity is not None:
        assert activity in CDS_ACTIVITIES
    return dict(
        category=category,
        category_reason="sign_template",
        cds_activity=activity,
        local_rule_type=category,
        user_classes=classes,
        conditions=conditions,
        role=role,
        max_stay_minutes=limit_minutes(d),
        template_flags=flags,
    )


class Domains:
    def __init__(self, metadata):
        fields = {f["name"]: f for f in metadata["fields"]}

        def values(name):
            return {
                str(v["code"]): v["name"] for v in fields[name]["domain"]["codedValues"]
            }

        self.days = values("STARTDAY_1")
        self.hours = values("STARTTIME_1")
        self.arrows = values("SIGNARROWDIRECTION")

    def band(self, startday, endday, starttime, endtime):
        raw = [clean(x) for x in [startday, endday, starttime, endtime]]
        flags = []
        a, b, c, d = raw
        day_start = self.days.get(a)
        day_end = self.days.get(b)
        time_start = self.hours.get(c)
        time_end = self.hours.get(d)
        result = dict(
            raw=raw,
            day_start=day_start,
            day_end=day_end,
            time_start_label=time_start,
            time_end_label=time_end,
        )
        if not any(raw):
            result["status"] = "missing"
            return result
        if day_start == day_end == "ANYTIME":
            result["days_of_week"] = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
        elif day_start == "Schooldays" or day_end == "Schooldays":
            result["designated_period"] = "school days"
        elif a in map(str, range(1, 8)) and b in map(str, range(1, 8)):
            days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
            i = int(a) - 1
            j = int(b) - 1
            result["days_of_week"] = [days[(i + n) % 7] for n in range((j - i) % 7 + 1)]
        else:
            flags.append("missing_or_unknown_day")

        def clock(label):
            if not label or label in ["BLANK", "ANYTIME"]:
                return None
            m = re.fullmatch(r"(\d{2})(\d{2})([AP])", label)
            if not m:
                return None
            h, minute = int(m[1]), int(m[2])
            h = h % 12 + (12 if m[3] == "P" else 0)
            return f"{h:02d}:{minute:02d}"

        if time_start == time_end == "ANYTIME":
            result["all_day"] = True
        else:
            start, end = clock(time_start), clock(time_end)
            if start is None or end is None:
                flags.append("missing_or_unknown_time")
            elif start == end:
                flags.append("equal_time_bounds_ambiguous")
            else:
                result.update(
                    time_of_day_start=start, time_of_day_end=end, overnight=end < start
                )
        result["status"] = (
            "partial"
            if flags
            else "conditional" if "designated_period" in result else "decoded"
        )
        result["flags"] = flags
        return result


def classify_row(row, domains, related_bands=None):
    out = template(
        row.get("SIGNCODE"), row.get("SignDescription"), row.get("PARKINGGROUP")
    )
    flags = list(out.pop("template_flags"))
    supplied = limit_minutes(clean(row.get("SIGNTEXT")))
    inferred = out["max_stay_minutes"]
    if supplied is not None and inferred is not None and supplied != inferred:
        out["max_stay_minutes"] = None
        flags.append("text_template_duration_conflict")
    elif supplied is not None:
        out["max_stay_minutes"] = supplied
    if (
        out["category"] in ["time_limited", "residential_permit"]
        and out["max_stay_minutes"] is None
    ):
        flags.append("duration_not_resolved")
    source_bands = []
    for i in range(1, 5):
        band = [
            row.get(f"{x}_{i}") for x in ["STARTDAY", "ENDDAY", "STARTTIME", "ENDTIME"]
        ]
        if any(clean(x) for x in band):
            source_bands.append(band)
    related = related_bands or []
    unique = {tuple(clean(x) for x in band) for band in source_bands}
    unique_related = {
        tuple(clean(b.get(k)) for k in ["STARTDAY", "ENDDAY", "STARTTIME", "ENDTIME"])
        for b in related
    }
    unique_related.discard(("", "", "", ""))
    if unique_related and unique and unique_related != unique:
        flags.append("uploaded_related_schedule_difference")
    merged = sorted(unique | unique_related)
    bands = [domains.band(*b) for b in merged]
    if not bands:
        text = (
            clean(row.get("SignDescription")) + " " + clean(row.get("SIGNTEXT"))
        ).upper()
        if (
            re.search(r"ANY\s*TIME", text)
            and "EXCEPT" not in text
            and out["category"] != "mixed_rules"
        ):
            bands = [
                dict(
                    status="explicit_anytime_text",
                    all_day=True,
                    days_of_week=["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
                )
            ]
        else:
            flags.append("schedule_not_supplied")
    for band in bands:
        flags.extend(band.get("flags", []))
    if any(b.get("status") == "conditional" for b in bands):
        flags.append("external_calendar_required")
    arrow = domains.arrows.get(clean(row.get("SIGNARROWDIRECTION")))
    if arrow is None:
        flags.append("arrow_missing_or_unknown")
    if not clean(row.get("BLOCKFACEKEY")):
        flags.append("blockface_key_missing")
    zone = clean(row.get("ParkingZoneID")) or clean(row.get("ZONE_ID"))
    if out["category"] in ["residential_permit", "residents_only"] and not zone:
        flags.append("permit_zone_missing")
    out.update(
        schedule=dict(
            time_zone="America/New_York",
            bands=bands,
            status=(
                "needs_review"
                if any(
                    x in flags
                    for x in [
                        "schedule_not_supplied",
                        "missing_or_unknown_day",
                        "missing_or_unknown_time",
                        "equal_time_bounds_ambiguous",
                        "uploaded_related_schedule_difference",
                    ]
                )
                else (
                    "conditional"
                    if any(b.get("status") == "conditional" for b in bands)
                    or out["conditions"]
                    else "decoded"
                )
            ),
        ),
        arrow=arrow,
        permit_zone=zone,
        review_flags=sorted(set(flags)),
    )
    out["needs_review"] = bool(flags)
    out["color"] = CATEGORIES[out["category"]]["color"]
    out["evaluated_parking_permission"] = None
    return out
