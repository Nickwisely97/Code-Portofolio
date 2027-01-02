# Product Recommendation: Item-Based Collaborative Filtering

**Skills:** Implicit-feedback recommendation, sparse matrices, item-item collaborative filtering, baseline design, out-of-time evaluation (hit rate, precision, coverage), segment breakdowns, executive reporting.

## Problem
A UK online gift-ware retailer, many of whose customers are wholesalers [S1], wants to show each returning customer ten products, in an e-mail or on its home page. It has three options:
- remind customers of what they already buy;
- show its best-sellers;
- recommend what similar customers bought ("customers who bought this also bought") [S2][S3].

Which works depends on the goal, so both goals are tested:
- **Any item:** the customer buys at least one of the ten.
- **New items:** the customer buys at least one of the ten that they have never bought before. This is what a recommendation adds that a reminder list cannot.

This project uses the same data as the [customer segmentation project](../Customer%20Segmentation%20-%20RFM%2C%20K-Means%20and%20Regularized%20Regression/README.md). It replaces an earlier recommender demo.

## Key results
Each method learned from the 12 months before 1 Sep 2011 and was scored on what 2,148 customers bought from Sep to Nov 2011. Hit rate is the share of customers who bought at least one of their ten products ([code/product_recommendation_analysis.ipynb](code/product_recommendation_analysis.ipynb)).

| Method | How the ten products are picked | Any item | New items | Catalogue shown |
|---|---|---|---|---|
| Popular | Bought by the most customers in the last 12 months | 56% | 32% | 0.3% |
| Trending | Bought by the most customers in the last 30 days | 48% | 31% | 0.3% |
| **Buy again** | The customer's own products, most re-ordered first | **85%** | - | 44% |
| **Item-item CF** | Products bought by the same customers as the customer's own | 67% | **43%** | 28% |
| Buy again + CF | Five of the customer's own products, then five new ones from CF | 81% | 31% | 36% |

"Catalogue shown" is the share of the 3,707 products that appear in at least one list (any-item goal).

- **For any purchase, the reminder list wins** (85%) in all three test quarters (84-86%). Many customers re-order the same lines.
- **For products a customer has never bought, CF wins** (43% against 32% for best-sellers, 34% more buyers).
  - It wins in two of three quarters.
  - The exception is the quarter from 1 Jun 2011. There the 30-day trending list did better (46% against 42%), but it fell to 31% in the quarter from September. Trending swings with the month; CF held at 41-43%.
- **The 5 + 5 mix keeps most of both.** It keeps 81% on any item. Its five suggestions alone find a new product for 31% of customers, about what ten best-sellers do.
- **Light buyers gain most from recommendations.** CF finds a new product for 48% of customers with one order in the past year, and for 36% of those with more than ten. It beats best-sellers in every group.
- **Short lists favour reminders.**
  - With one slot, Buy again hits 49% and CF 27%.
  - Going from 10 to 20 products adds 5 points for Buy again and 12 for CF.
- **The pairs CF learns make sense to a buyer:**
  - colour and size variants (red and white hanging heart T-light holders; large and small wicker hearts, bought together by 61% of the larger one's buyers);
  - matching sets (a 3-tier cake stand and a teacup and saucer in the same Regency design).

![Hit rate per method, any item and new items](result/figures/method_scores.png)

## Method
1. **Cleaning** (`data_loader.py`, shared with the segmentation project). From 1,067,371 invoice lines, the following are removed:
   - duplicates;
   - lines without a Customer ID;
   - non-product codes (postage, fees);
   - zero prices.

   Returns (invoices starting with "C" [S1]) are left out of the purchase history.
2. **Customer x product matrix** (`recommender.py`). 1 if the customer bought the product in the 12 months before the test date, else 0.
   - Quantities are not used: wholesalers buying hundreds of units would decide every similarity.
   - About 4,300 customers x 3,700 products; 1.6% of the cells are filled.
3. **Item-item collaborative filtering** [S2]. Two products are similar when the same customers buy them: cosine similarity between their columns.
   - A customer's score for a product is the sum of its similarities to everything they bought.
   - The product-to-product table is computed once, which is why the method scales to large catalogues [S3].
4. **Baselines.** Popular, Trending (last 30 days) and Buy again (most re-ordered first). A popularity list is a baseline that more complex methods often fail to beat by much [S4].
   - For the new-items goal, products the customer already bought are left out of every list.
   - Buy again has no new-items version.
5. **Out-of-time test.**
   - Three test dates: 1 Mar, 1 Jun and 1 Sep 2011.
   - Each method learns from the 12 months before the date and is scored on the 3 months after.
   - Only customers who bought in both periods count, and only products that existed in the training year.
6. **Breakdowns** on the 1 Sep 2011 test: the hit rate by the number of orders in the training year, and by list length (1 to 20).

## Metrics
- **Hit rate at 10:** share of customers who bought at least one of their ten products in the 3 months after the test date.
- **Precision at 10** (in the result table): average share of the ten products that were bought.
- **Catalogue shown (coverage):** share of products that appear in at least one customer's list.
- **New items:** a product counts only if the customer had not bought it in the 12 months before the test date.

## Limitations
- **A hit is not an extra sale.** This is a replay of past purchases: the customer bought the product, but the list did not cause it, and many would have bought anyway. Only an A/B test with real customers measures the extra sales.
- **One shop, two years.** A UK gift-ware retailer with many wholesalers, 2009-2011. In a shop where customers rarely re-order, the reminder list would be weaker.
- **Cold start.** Products first sold after the test date, and customers with no history, get no CF recommendations; they would have to be shown best-sellers.
- **22% of lines have no Customer ID** and are left out.
- **Purchase history only.** Price, margin and stock are not considered. A real list would filter out-of-stock products and might favour higher margins.

## Project structure
```
Product Recommendation - Item-Based Collaborative Filtering/
├── code/
│   ├── product_recommendation_analysis.ipynb   # the analysis, step by step
│   ├── data_loader.py      # download, load and clean the invoice lines
│   ├── recommender.py      # the five methods, the test and the breakdowns
│   ├── pipeline.py         # runs everything and saves the result tables
│   ├── plotting.py         # charts
│   └── report_builder.py   # executive PowerPoint deck
├── data/
│   └── online_retail_II_raw.parquet   # all 1,067,371 raw lines (7 MB)
├── result/
│   ├── *.csv               # result tables
│   ├── figures/            # charts
│   └── slides/             # executive deck
├── requirements.txt
└── README.md
```

## How to run
```bash
pip install -r requirements.txt
cd code
jupyter notebook product_recommendation_analysis.ipynb
```
- By default the notebook loads the saved result tables (`RUN_ANALYSIS = False`).
- Set `RUN_ANALYSIS = True` to rerun all three tests from the raw data (about a minute).
- If `data/online_retail_II_raw.parquet` is missing, it is rebuilt from the UCI download (about 5 minutes).
- The deck is built from shared code: it imports the design system from `Project/Executive_Report_Template`.

## Sources
- **[S1]** Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D. CC BY 4.0. The source for: the retailer description (gift-ware, many wholesalers), the date range, and the meaning of invoice numbers starting with "C".
- **[S2]** Sarwar, B., Karypis, G., Konstan, J., & Riedl, J. (2001). Item-based collaborative filtering recommendation algorithms. *Proceedings of the 10th International World Wide Web Conference*, 285-295. https://doi.org/10.1145/371920.372071
- **[S3]** Linden, G., Smith, B., & York, J. (2003). Amazon.com recommendations: Item-to-item collaborative filtering. *IEEE Internet Computing*, 7(1), 76-80. https://doi.org/10.1109/MIC.2003.1167344. An industry report written by Amazon engineers about Amazon's own system.
- **[S4]** Cremonesi, P., Koren, Y., & Turrin, R. (2010). Performance of recommender algorithms on top-N recommendation tasks. *Proceedings of the 4th ACM Conference on Recommender Systems*, 39-46. https://doi.org/10.1145/1864708.1864721. The source for the claim that a most-popular list is a strong baseline for top-N lists.
