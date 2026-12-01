# Validation summary

| task | category | F2P | native nop/oracle | harbor nop/oracle | mutation kill | lint | novelty | attempts | cost $ | turns |
|---|---|---|---|---|---|---|---|---|---|---|
| group-command-aliases | command_dispatch | 10 | 0.0/1.0 | 0.0/1.0 | 23/25 (92%) | clean | ok | 1 | 0.5029 | 22 |
| option-conflicts-with | param_interaction | 10 | 0.0/1.0 | 0.0/1.0 | 19/20 (95%) | clean | ok | 1 | 0.2849 | 16 |
| choice-allow-prefix | type_behaviour_change | 10 | 0.0/1.0 | 0.0/1.0 | 15/16 (94%) | clean | ok | 1 | 0.2636 | 13 |
| duration-param-type | new_param_type | 26 | 0.0/1.0 | 0.0/1.0 | 32/33 (97%) | clean | ok | 1 | 0.3411 | 21 |
| option-help-groups | help_rendering | 10 | 0.0/1.0 | 0.0/1.0 | 7/7 (100%) | clean | ok | 1 | 0.2899 | 19 |

Diversity: unique categories = True, max pairwise Jaccard = 0.4 (threshold 0.5) -> OK
ALL OK: True
