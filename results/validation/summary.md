# Validation summary

1334 runs, 390384 passengers, 0 errors. Times in seconds; "worst" is the worst over all runs in the row.

| Building | Load (/min) | Algorithm | Runs | Passengers | Errors | Mean total | Worst total | Worst / direct | Late vs early | Retries | Missed pickups |
|---|---|---|---|---|---|---|---|---|---|---|---|
| example | 2 | fair | 80 | 4819 | 0 | 40.3 | 201.2 | 30.8 | 2.23 | 0 | 5 |
| example | 2 | insertion | 80 | 4819 | 0 | 40.1 | 262.6 | 28.1 | 2.10 | 0 | 3 |
| example | 4 | fair | 80 | 9752 | 0 | 59.0 | 334.3 | 55.5 | 2.33 | 0 | 72 |
| example | 4 | insertion | 80 | 9752 | 0 | 57.9 | 368.7 | 62.7 | 2.07 | 0 | 86 |
| example | 8 | fair | 80 | 19434 | 0 | 108.0 | 589.3 | 136.2 | 1.91 | 0 | 820 |
| example | 8 | insertion | 80 | 19434 | 0 | 102.9 | 816.1 | 103.5 | 1.91 | 0 | 768 |
| example | 12 | fair | 80 | 29055 | 0 | 169.7 | 995.4 | 208.9 | 2.45 | 0 | 4294 |
| example | 12 | insertion | 80 | 29055 | 0 | 165.1 | 1081.1 | 203.6 | 2.45 | 0 | 4275 |
| example | 16 | fair | 80 | 38610 | 0 | 268.3 | 1578.0 | 351.2 | 3.72 | 0 | 11409 |
| example | 16 | insertion | 80 | 38610 | 0 | 260.2 | 1798.8 | 339.3 | 3.63 | 0 | 11140 |
| example | 20 | fair | 80 | 48327 | 0 | 391.0 | 2140.6 | 493.2 | 3.60 | 0 | 21774 |
| example | 20 | insertion | 80 | 48327 | 0 | 384.4 | 2245.8 | 504.2 | 3.74 | 0 | 21099 |
| slow_boarding | 4 | fair | 20 | 2444 | 0 | 84.3 | 502.7 | 87.4 | 2.99 | 0 | 53 |
| slow_boarding | 4 | insertion | 20 | 2444 | 0 | 80.2 | 763.2 | 96.1 | 2.83 | 0 | 33 |
| slow_boarding | 8 | fair | 20 | 4852 | 0 | 191.5 | 930.1 | 219.6 | 1.95 | 0 | 561 |
| slow_boarding | 8 | insertion | 20 | 4852 | 0 | 182.2 | 1239.0 | 161.4 | 1.74 | 0 | 519 |
| slow_boarding | 12 | fair | 20 | 7277 | 0 | 368.6 | 1811.4 | 395.4 | 2.74 | 0 | 2323 |
| slow_boarding | 12 | insertion | 20 | 7277 | 0 | 361.7 | 1844.3 | 427.9 | 2.79 | 0 | 2263 |
| small_cars | 4 | fair | 20 | 2444 | 0 | 87.0 | 524.8 | 84.7 | 3.78 | 0 | 404 |
| small_cars | 4 | insertion | 20 | 2444 | 0 | 84.4 | 713.0 | 96.8 | 3.27 | 0 | 345 |
| small_cars | 8 | fair | 20 | 4852 | 0 | 405.9 | 1763.4 | 299.4 | 4.60 | 0 | 3027 |
| small_cars | 8 | insertion | 20 | 4852 | 0 | 394.3 | 2293.8 | 340.4 | 3.83 | 0 | 2795 |
| small_cars | 12 | fair | 20 | 7277 | 0 | 893.5 | 3661.3 | 615.3 | 4.85 | 0 | 5701 |
| small_cars | 12 | insertion | 20 | 7277 | 0 | 864.8 | 3786.5 | 637.4 | 3.81 | 0 | 5479 |
| three_elevators | 4 | fair | 20 | 2444 | 0 | 37.1 | 137.1 | 18.1 | 1.41 | 0 | 1 |
| three_elevators | 4 | insertion | 20 | 2444 | 0 | 37.0 | 183.1 | 19.4 | 1.41 | 0 | 1 |
| three_elevators | 8 | fair | 20 | 4852 | 0 | 55.7 | 265.6 | 34.6 | 1.39 | 0 | 26 |
| three_elevators | 8 | insertion | 20 | 4852 | 0 | 53.9 | 292.4 | 41.5 | 1.37 | 0 | 27 |
| three_elevators | 12 | fair | 20 | 7277 | 0 | 80.2 | 312.6 | 52.6 | 1.51 | 0 | 135 |
| three_elevators | 12 | insertion | 20 | 7277 | 0 | 77.5 | 520.9 | 53.6 | 1.47 | 0 | 125 |

## Edge cases

| Case | Algorithm | Passengers | Errors | Mean total | Worst total | Retries |
|---|---|---|---|---|---|---|
| basement_only_e1 | fair | 40 | 0 | 138.6 | 274.7 | 0 |
| basement_only_e1 | insertion | 40 | 0 | 151.8 | 278.8 | 0 |
| burst_everywhere | fair | 23 | 0 | 126.3 | 278.7 | 0 |
| burst_everywhere | insertion | 23 | 0 | 126.3 | 278.7 | 0 |
| burst_from_lobby | fair | 60 | 0 | 157.9 | 358.2 | 0 |
| burst_from_lobby | insertion | 60 | 0 | 157.8 | 347.2 | 0 |
| overload_30 | fair | 294 | 0 | 496.9 | 1327.0 | 0 |
| overload_30 | insertion | 294 | 0 | 504.5 | 1382.0 | 0 |
| same_trip_repeated | fair | 30 | 0 | 90.9 | 177.9 | 0 |
| same_trip_repeated | insertion | 30 | 0 | 90.9 | 177.9 | 0 |
| single | fair | 1 | 0 | 34.9 | 34.9 | 0 |
| single | insertion | 1 | 0 | 34.9 | 34.9 | 0 |
| two_hours_lunch_8 | fair | 1028 | 0 | 106.4 | 443.4 | 0 |
| two_hours_lunch_8 | insertion | 1028 | 0 | 101.2 | 587.0 | 0 |
