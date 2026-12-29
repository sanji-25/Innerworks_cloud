"""Adaptive series strategy helper matching shorts/AUTOMATION.md without fabricating data."""
from statistics import median


def decide_series_plan(pilot_stats: dict | None, comparable_shorts: list[dict]) -> dict:
    """Apply AUTOMATION.md decision rules strictly from real YouTube Analytics rows.

    Each stats dict should contain numeric keys:
      - engaged_views
      - average_view_percentage
    Optional keys reported transparently if present:
      - likes, comments, shares, subscribers_gained, viewed_vs_swiped_away (Studio-only)
    """
    if not pilot_stats or len(comparable_shorts) < 5:
        return {
            'decision': 'standalone',
            'max_parts': 1,
            'reason': 'Fewer than 5 comparable Shorts or incomplete two-day analytics; produce a fresh standalone episode.',
            'diagnostics': ['No fabricated baselines used. Gather at least 5 comparable 2-day Shorts reports first.'],
            'data_complete': False,
        }

    ev = pilot_stats.get('engaged_views')
    apv = pilot_stats.get('average_view_percentage')
    comp_ev = [c['engaged_views'] for c in comparable_shorts[:5] if c.get('engaged_views') is not None]
    comp_apv = [c['average_view_percentage'] for c in comparable_shorts[:5] if c.get('average_view_percentage') is not None]
    if ev is None or apv is None or len(comp_ev) < 5 or len(comp_apv) < 5:
        return {
            'decision': 'standalone',
            'max_parts': 1,
            'reason': 'Missing engaged_views or average_view_percentage metrics; hold continuation decision and make a fresh standalone.',
            'diagnostics': ['Wait for YouTube Analytics reporting dates before comparing.'],
            'data_complete': False,
        }

    med_ev = float(median(comp_ev))
    med_apv = float(median(comp_apv))
    reach_ratio = ev / med_ev if med_ev > 0 else 0.0
    diagnostics = []

    if ev < med_ev and apv < med_apv:
        decision = 'retire_after_part_1'
        max_parts = 1
        reason = 'Below both median engaged views and median average percentage viewed.'
        diagnostics.append('Show the impossible rule in action sooner (frame 0–1.5s) and tighten middle exposition.')
    elif reach_ratio >= 1.5 and apv >= med_apv:
        decision = 'extend_4_to_5_parts'
        max_parts = 5
        reason = f'High performance ({reach_ratio:.2f}x median reach and >= median retention): plan 4 parts, extend to 5 if results hold.'
        diagnostics.append('Keep cast appearances, lantern/world lore, and voice continuity locked across parts.')
    else:
        decision = 'continue_2_to_3_parts'
        max_parts = 3
        reason = f'Average performance ({reach_ratio:.2f}x median reach vs {med_apv:.1f}% median retention): cap at 2–3 parts.'
        if apv < med_apv:
            diagnostics.append('Retention trails median: shorten exposition and move the conflict/consequence earlier.')
        if ev < med_ev:
            diagnostics.append('Reach trails median: sharpen opening visual hook and title curiosity gap.')

    if pilot_stats.get('viewed_vs_swiped_away') is None:
        diagnostics.append('Note: viewed-vs-swiped-away is Studio-only (not returned by public YouTube Analytics API v2).')

    return {
        'decision': decision,
        'max_parts': max_parts,
        'median_engaged_views': round(med_ev, 1),
        'median_average_view_percentage': round(med_apv, 2),
        'reach_ratio': round(reach_ratio, 2),
        'reason': reason,
        'diagnostics': diagnostics,
        'data_complete': True,
    }
