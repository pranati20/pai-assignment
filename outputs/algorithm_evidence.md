# Data structure & algorithm evidence

## Item co-occurrence graph

| property           |      value |
|:-------------------|-----------:|
| nodes (items)      |   167      |
| edges (item pairs) |  6260      |
| baskets            | 14963      |
| density            |     0.4516 |

Adjacency-map sample: `graph._adj['whole milk']` (first 5 neighbours)

```python
{'other vegetables': 222, 'rolls/buns': 209, 'soda': 174, 'yogurt': 167, 'sausage': 134}
```

## Heap top-k: strongest item pairs

| item_a           | item_b     |   baskets_together |
|:-----------------|:-----------|-------------------:|
| other vegetables | whole milk |                222 |
| rolls/buns       | whole milk |                209 |
| soda             | whole milk |                174 |
| whole milk       | yogurt     |                167 |
| other vegetables | rolls/buns |                158 |
| other vegetables | soda       |                145 |
| sausage          | whole milk |                134 |
| tropical fruit   | whole milk |                123 |
| rolls/buns       | soda       |                121 |
| other vegetables | yogurt     |                121 |

## Hub items (weighted degree)

| item             |   weighted_degree |
|:-----------------|------------------:|
| whole milk       |              4533 |
| other vegetables |              3362 |
| rolls/buns       |              3174 |
| soda             |              2784 |
| yogurt           |              2551 |
| tropical fruit   |              2002 |
| root vegetables  |              1969 |
| sausage          |              1918 |
| bottled water    |              1723 |
| pastry           |              1529 |

## 'Customers who bought whole milk also bought…' (rank by confidence)

| item             |   together |   confidence |   lift |
|:-----------------|-----------:|-------------:|-------:|
| other vegetables |        222 |        0.094 |  0.769 |
| rolls/buns       |        209 |        0.088 |  0.804 |
| soda             |        174 |        0.074 |  0.758 |
| yogurt           |        167 |        0.071 |  0.823 |
| sausage          |        134 |        0.057 |  0.94  |

## '…bought sausage also bought…' (rank by lift, min 20 together)

| item              |   together |   confidence |   lift |
|:------------------|-----------:|-------------:|-------:|
| beverages         |         23 |        0.025 |  1.537 |
| curd              |         44 |        0.049 |  1.447 |
| frozen vegetables |         31 |        0.034 |  1.226 |
| bottled beer      |         50 |        0.055 |  1.222 |
| yogurt            |         86 |        0.095 |  1.109 |

## BFS from 'brandy' (max 2 hops, edge weight >= 10)

| item              |   hops |   direct_weight |
|:------------------|-------:|----------------:|
| whole milk        |      1 |              13 |
| baking powder     |      2 |               1 |
| beef              |      2 |               0 |
| berries           |      2 |               1 |
| beverages         |      2 |               0 |
| bottled beer      |      2 |               1 |
| bottled water     |      2 |               1 |
| brown bread       |      2 |               1 |
| butter            |      2 |               1 |
| butter milk       |      2 |               1 |
| cake bar          |      2 |               0 |
| candles           |      2 |               0 |
| candy             |      2 |               1 |
| canned beer       |      2 |               2 |
| canned fish       |      2 |               1 |
| canned vegetables |      2 |               0 |
| cat food          |      2 |               1 |
| chewing gum       |      2 |               2 |
| chicken           |      2 |               1 |
| chocolate         |      2 |               1 |

## Largest baskets (heap top-k)

|   basket_code |   member_id | date       |   basket_size | items                                                                                                             |
|--------------:|------------:|:-----------|--------------:|:------------------------------------------------------------------------------------------------------------------|
| 1780_20150712 |        1780 | 2015-07-12 |            10 | beverages, curd, newspapers, other vegetables, pip fruit, rolls/buns, sausage, soft cheese, specialty bar, yogurt |
| 4941_20150115 |        4941 | 2015-01-15 |             9 | bottled beer, canned beer, domestic eggs, ham, hamburger meat, pickled vegetables, rolls/buns, salty snack, soda  |
| 4486_20151109 |        4486 | 2015-11-09 |             9 | canned beer, citrus fruit, frozen vegetables, ham, onions, other vegetables, tropical fruit, whole milk, yogurt   |
| 4207_20150828 |        4207 | 2015-08-28 |             9 | citrus fruit, curd, dessert, other vegetables, pastry, red/blush wine, sausage, specialty chocolate, white bread  |
| 3814_20150721 |        3814 | 2015-07-21 |             9 | canned beer, chicken, citrus fruit, hygiene articles, napkins, shopping bags, uht-milk, white wine, whole milk    |

## Timing on this dataset

- Build graph from 14,963 baskets: 57.2 ms
- Top-10 of 6,260 edges with heap: 2.05 ms (full sort: 1.06 ms)

## Analytics summary

| metric                 | value      |
|:-----------------------|:-----------|
| records (basket lines) | 38006      |
| total units            | 38765      |
| unique members         | 3898       |
| unique items           | 167        |
| baskets                | 14963      |
| avg basket size        | 2.54       |
| first date             | 2014-01-01 |
| last date              | 2015-12-30 |

### Least frequent items

| item_name             |   baskets |   units |   support_% |
|:----------------------|----------:|--------:|------------:|
| kitchen utensil       |         1 |       1 |        0.01 |
| preservation products |         1 |       1 |        0.01 |
| baby cosmetics        |         3 |       3 |        0.02 |
| bags                  |         4 |       4 |        0.03 |
| frozen chicken        |         5 |       5 |        0.03 |

### Most common triples

| combination                                |   baskets |
|:-------------------------------------------|----------:|
| sausage + whole milk + yogurt              |        22 |
| rolls/buns + whole milk + yogurt           |        20 |
| other vegetables + rolls/buns + whole milk |        18 |
| rolls/buns + sausage + whole milk          |        17 |
| other vegetables + whole milk + yogurt     |        17 |

### Repeat purchases

| item_name        |   repeat_buyers |   buyers |   repeat_rate_% |
|:-----------------|----------------:|---------:|----------------:|
| whole milk       |             459 |     1786 |            25.7 |
| other vegetables |             316 |     1468 |            21.5 |
| rolls/buns       |             249 |     1363 |            18.3 |
| soda             |             206 |     1222 |            16.9 |
| yogurt           |             163 |     1103 |            14.8 |
