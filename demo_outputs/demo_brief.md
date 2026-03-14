# Demo Brief: Recycling Gap Diagnosis and Mobile Support

## What this analysis covers

- Existing recycling network: 8,858 points
- Residential estate nodes used as gap anchors: 765
- Waste management facilities used as feasibility anchors: 24
- Geographic unit for supply pressure context: district

## Headline readout

This prototype is strong enough to support a competition demo that identifies where recycling service gaps are most likely to exist and where mobile recycling vehicles can be deployed first. It should be presented as a prioritization and intervention framework, not as a real-time optimization engine.

The top-ranked locations are driven by three signals:

1. weak nearby recycling supply within 300m to 500m
2. limited material variety or service richness around the estate
3. district-level housing pressure relative to available recycling points

## Equity context

The latest housing income table in the workspace shows that in 2025 Q1, median monthly household income was HK$20,200 for public rental housing versus HK$40,400 for private permanent housing. This supports an equity-first framing for the wider policy story, although this statistic is contextual and is not directly part of the estate ranking formula.

## Top 5 pressure districts

| district_id | district_pressure_score | district_recycling_points | district_estate_nodes | district_recycling_per_estate |
| --- | --- | --- | --- | --- |
| Kowloon_City | 93.75 | 536 | 72 | 7.44 |
| Yau_Tsim_Mong | 93.68 | 360 | 63 | 5.71 |
| Yuen_Long | 87.28 | 642 | 71 | 9.04 |
| Islands | 73.36 | 353 | 45 | 7.84 |
| Tuen_Mun | 73.03 | 503 | 53 | 9.49 |

## Top 10 mobile support candidates

| estate_name | district_id | priority_score | recommended_action | reason_summary |
| --- | --- | --- | --- | --- |
| IL PICCO VILLAGE OWNERS' COMMITTEE | Islands | 90.87 | Weekly mobile recycling support | limited immediate recycling access; limited material variety nearby; logistically close to waste facility support |
| OWNERS' COMMITTEE OF GALORE GARDEN | Yuen_Long | 89.93 | Weekly mobile recycling support | limited immediate recycling access; limited material variety nearby; high residential pressure within district |
| OWNERS COMMITTEE OF MOUNTAIN VIEW | Tuen_Mun | 88.74 | Weekly mobile recycling support | limited immediate recycling access; limited material variety nearby; logistically close to waste facility support |
| EMERALD VILLA OWNERS' COMMITTEE | Yuen_Long | 88.09 | Weekly mobile recycling support | limited immediate recycling access; limited material variety nearby; high residential pressure within district |
| BIJOU HAMLET VILLAGE OWNERS' COMMITTEE | Islands | 87.85 | Weekly mobile recycling support | limited immediate recycling access; limited material variety nearby; logistically close to waste facility support |
| DRAGON OASIS OWNERS' COMMITTEE | Tuen_Mun | 87.40 | Weekly mobile recycling support | limited immediate recycling access; limited material variety nearby; logistically close to waste facility support |
| DRAGON COVE OWNERS' COMMITTEE | Tuen_Mun | 87.10 | Weekly mobile recycling support | limited immediate recycling access; limited material variety nearby; logistically close to waste facility support |
| CENFA VILLA OWNERS' COMMITTEE | Tuen_Mun | 87.07 | Weekly mobile recycling support | limited immediate recycling access; limited material variety nearby; logistically close to waste facility support |
| PARK VILLA & PARK HILLCREST OWNERS' COMMITTEE | Yuen_Long | 87.07 | Weekly mobile recycling support | limited immediate recycling access; limited material variety nearby; high residential pressure within district |
| DRAGON COVE PHASE 3 OWNERS' COMMITTEE | Tuen_Mun | 87.06 | Weekly mobile recycling support | limited immediate recycling access; limited material variety nearby; logistically close to waste facility support |

## Demo-safe claims

- We can show where service gaps are more likely.
- We can rank estates or clusters for mobile recycling support.
- We can explain why these locations rise to the top.
- We should not claim route optimality, real-time demand prediction, or confirmed downstream recycling outcomes.

## Key assumptions

- Estate districts are inferred from the nearest existing recycling point.
- Local service adequacy is approximated using nearby station count, weighted station richness, and material variety.
- Mobile recycling support is framed as a flexible supplement to the fixed network.
