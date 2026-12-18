"""Explanation layer. Default = plain template (works offline, no cost).
Set PEAKMETER_USE_AGENT=1 to use a Strands agent on Bedrock. The agent can only
get numbers by calling the deterministic tools below, never by doing maths itself."""
import os
from .tariff import load_tariff, bill, slab_info
from .projection import project_units


def template_explanation(r: dict) -> str:
    s = (f"At your current pace you will use about {r['projected_units']} units and "
         f"pay about Rs {r['projected_bill']} (slab {r['current_slab']}).")
    if r["units_to_cliff"] is not None:
        s += f" You are {r['units_to_cliff']} units away from the next cliff."
        p_min = r.get("cliff_penalty_min")
        p_max = r.get("cliff_penalty_max")
        if p_min is not None and p_max is not None:
            est = " (estimate)" if r.get("cliff_is_estimate") else ""
            if p_min == p_max:
                s += f" Crossing it adds ~Rs {p_min}{est}."
            else:
                s += f" Crossing it adds Rs {p_min}-Rs {p_max}{est}."
    if r["advice"]:
        cuts = ", ".join(f"{a['appliance']} by {a['cut_minutes_per_day']} min/day"
                         for a in r["advice"])
        s += f" To drop a slab, cut {cuts}."
    elif r["advice_note"]:
        s += " " + r["advice_note"]
    return s


def explain(result: dict, payload: dict) -> str:
    if os.getenv("PEAKMETER_USE_AGENT") != "1":
        return template_explanation(result)
    try:  # UNTESTED locally: needs `pip install strands-agents` + Bedrock model access
        from strands import Agent, tool
        from strands.models import BedrockModel

        utility = payload.get("utility", "sample")

        @tool
        def calculate_bill(units: int) -> dict:
            """Exact bill and slab info for a number of units."""
            t = load_tariff(utility)
            return {"bill": bill(units, t), "slab": slab_info(units, t)}

        @tool
        def project_month_end(units_so_far: int, days_elapsed: int, billing_days: int) -> int:
            """Projected month-end units at the current daily pace."""
            return project_units(units_so_far, days_elapsed, billing_days)

        agent = Agent(
            model=BedrockModel(model_id=os.environ["PEAKMETER_MODEL_ID"]),
            tools=[calculate_bill, project_month_end],
            system_prompt=("You explain electricity bill forecasts in 3 short sentences. "
                           "Never do arithmetic yourself; call the tools for every number."),
        )
        return str(agent(f"Explain this result to a hostel student: {result}"))
    except Exception:
        return template_explanation(result)
