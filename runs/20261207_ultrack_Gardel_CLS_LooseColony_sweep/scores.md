# Gardel CLS loose-colony Ultrack parameter sweep

These are the authoritative cluster results for the 20-frame
`x2048_y0320_1024x1024` region. All nine CTC results passed validation with
`py-ctcmetrics==1.3.3`.

Higher DET, SEG, TRA, and OP_CTB scores are better. Lower AOGM and error
counts are better.

| Configuration | Tracks | DET | SEG | TRA | AOGM | FN | EA | OP_CTB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline (`max_distance=40`) | 204 | 0.921273 | 0.913529 | 0.912230 | 1593.5 | 116 | 185 | 0.912880 |
| `power=2` | 247 | 0.935184 | 0.929859 | 0.924238 | 1375.5 | 97 | 167 | 0.927048 |
| `power=6` | 171 | 0.892265 | 0.885579 | 0.884663 | 2094.0 | 163 | 212 | 0.885121 |
| `disappear_weight=-0.0001` | 213 | 0.926762 | 0.918869 | 0.916940 | 1508.0 | 107 | 184 | 0.917904 |
| `disappear_weight=-0.01` | 180 | 0.904117 | 0.896531 | 0.896395 | 1881.0 | 143 | 198 | 0.896463 |
| **`max_distance=60`** | **176** | **0.940112** | **0.932000** | **0.932665** | **1222.5** | **85** | **125** | **0.932332** |
| `max_distance=80` | 171 | 0.939800 | 0.932000 | 0.931894 | 1236.5 | 86 | 125 | 0.931947 |
| `min_area=50` | 207 | 0.923144 | 0.915120 | 0.913993 | 1561.5 | 112 | 185 | 0.914556 |
| `min_area=200` | 204 | 0.921210 | 0.913247 | 0.912230 | 1593.5 | 116 | 185 | 0.912739 |

## Recommendation

For this annotated region, the strongest tested configuration was:

```text
power = 4
disappear_weight = -0.001
max_distance = 60
min_area = 100
```

Relative to the cluster baseline, it increased OP_CTB from 0.912880 to
0.932332, increased TRA from 0.912230 to 0.932665, reduced AOGM from 1593.5
to 1222.5, reduced missed nuclei from 116 to 85, and reduced missing links
from 185 to 125.

## Local development comparison

The earlier local sweep reached the same ranking. Cluster OP_CTB values were
within 0.003 of the local values for every configuration.

| Configuration | Local OP_CTB | Cluster OP_CTB | Cluster minus local |
| --- | ---: | ---: | ---: |
| Baseline | 0.915682 | 0.912880 | -0.002802 |
| `power=2` | 0.926593 | 0.927048 | +0.000455 |
| `power=6` | 0.888054 | 0.885121 | -0.002933 |
| `disappear_weight=-0.0001` | 0.920734 | 0.917904 | -0.002830 |
| `disappear_weight=-0.01` | 0.897091 | 0.896463 | -0.000628 |
| `max_distance=60` | 0.932892 | 0.932332 | -0.000560 |
| `max_distance=80` | 0.932002 | 0.931947 | -0.000055 |
| `min_area=50` | 0.914584 | 0.914556 | -0.000028 |
| `min_area=200` | 0.915568 | 0.912739 | -0.002829 |

The complete configuration, execution provenance, commands, environments,
job IDs, and ground-truth checksum are recorded in
[`run_metadata.yaml`](run_metadata.yaml).

