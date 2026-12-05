# Equity Academy — historical research and teaching app

## New repository: no terminal, no data collection, no API key

1. Extract Equity-Academy-Complete.zip on your computer.
2. Create a new GitHub repository (or upload to your existing repository).
3. Select **Add file → Upload files** and upload every file from the extracted
   folder at the repository root. In particular, keep **historical.csv.gz**
   compressed and next to **app.py**. It is the actual bundled data.
4. Commit to main. On Streamlit Community Cloud choose this repository,
   main branch, and app.py as the main file path. Deploy.
5. For future updates, keep historical.csv.gz unchanged. You only need new
   code files, not another data collection.

Required files: app.py, engine.py, metrics.py, requirements.txt, historical.csv.gz.
The README and build_data.py document the source. Do not run build_data.py to launch.
Optional .streamlit/config.toml sets the light theme; the app works without it.

## What is included
- 1,000 historical U.S.-listed ticker records, with 5 annual observations each,
  2014–2018 (5,000 company-years).
- Source annual price changes through 2019. No current quotes.
- Long and short historical screeners with an Overview, adjustable Screener,
  Stage analysis and complete final portfolio. Initial filtering and rank
  settings can be changed separately; numerical requirements exclude missing data.
- Individual company explorer with income statement, balance sheet, cash flow,
  historical trends, ratios, peer comparison and searchable list.
- Investing basics and actual historical strategy comparison, including a
  sensitivity test for extreme source returns.

## Data provenance and limitations
Financial statements, market capitalization, and subsequent annual adjusted-price
variation are extracted numeric fields from Nicolas Carbone's dataset:
https://www.kaggle.com/datasets/cnic92/200-financial-indicators-of-us-stocks-20142018
The downloaded historical CSV mirror is:
https://github.com/cafechungkhoan/chu_gia
2014–2018 Financial_Data.csv. Original source rights remain with their owners.
This is a curated educational extract, not a redistribution of all source fields.
The company names and industry metadata (not financial values) were joined as
available from https://github.com/JANalytics/us-stock-universe.
Historical tickers that have disappeared or changed may show ticker only;
current metadata can differ from historical identity. The 1,000-company cohort
was selected by available years, core financial-field completeness, and then
median market capitalization, without looking at price changes as a selection
criterion. This creates sample-selection/survivorship bias. The data includes
possible provider errors and outliers; it is not independently audited.

Historical backtest: fiscal-year y signals are tested using the following
year's price-return record (source y+2 price variation); e.g. 2014 financials
are used with 2016 price variation from the 2015 row. This extra lag reduces
but cannot eliminate lookahead bias because exact publication and trading dates
are not supplied. Compounding is based on equal exposure and annual rebalancing.
Missing chosen returns invalidate the cumulative result rather than becoming zero.
Unusually high source returns can dominate the benchmark. Sensitivity option
caps gains at +300% and is labeled as a modified series, not actual returns.
The sample benchmark is not an index. Short research is an approximate inverse
price-return model, not an actual short-trading simulation; no margin calls,
recalls, stock availability or taxes are modeled. Real short losses can exceed
initial exposure. No past outcome is a prediction.

Piotroski-style F-score and Beneish M-score are estimates owing to line-item
proxies. SNOA and ROC are simplified. PMAN, PFD and book-specific seven-year
margin measures are explained but not fabricated or ranked where unavailable.
P/E uses lower positive multiples by default; users can reverse direction.
