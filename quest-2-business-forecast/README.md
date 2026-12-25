# Quest 2 — Forecast for a Business (Document & Slides)

**Nexlevr Data Analyst (Advanced Track)**
*A 6-month sales & demand forecast written in plain, actionable language for a business owner.*

## Business Scenario
**Cedar & Bean Roastery** (Specialty Coffee & E-Commerce Retail) tracks 24 months of monthly orders, unit sales, and revenue across three channels: **Online Store**, **Retail Shop**, and **Subscriptions**. The owner needs a clear answer on what to expect over the next 6 months (`2027-01` to `2027-06`) for inventory ordering and cash-flow planning—without statistical jargon.

## Deliverables Included
- **Plain-Language Owner Report (`Document`)**:
  - [BUSINESS_OWNER_FORECAST_REPORT.md](./reports/BUSINESS_OWNER_FORECAST_REPORT.md)
  - [Business_Owner_Forecast_Report.pdf](./reports/Business_Owner_Forecast_Report.pdf)
  - Interactive Web Report (`docs/forecast/index.html`)
- **Owner Presentation (`Slides`)**:
  - Interactive 6-Slide Deck (`docs/forecast/slides.html`)
  - 16:9 Widescreen PDF Slide Deck ([Business_Owner_Forecast_Slides.pdf](./reports/Business_Owner_Forecast_Slides.pdf))
- **Forecast Workbook**: [sales_demand_forecast.xlsx](./reports/sales_demand_forecast.xlsx)

## How It Works
1. **Seasonal-Trend Forecasting**: Separates underlying monthly growth from recurring calendar seasonality (Jan–Feb post-holiday dip vs Nov–Dec holiday surge) per channel.
2. **Real-World Accuracy Check**: Holds out the last 4 months of actual sales and measures out-of-sample error (`MAPE` & `MAE`) before projecting forward.
3. **Three Planning Scenarios**:
   - **Conservative Floor**: Safe baseline for fixed costs (rent, payroll).
   - **Expected Plan (Base)**: Most realistic monthly revenue & unit demand.
   - **Upside Potential**: Planning ceiling if spring demand & promos outperform.
4. **Inventory Buffer**: Recommends ordering **Expected Units + 12% safety stock** to prevent stockouts without over-buying during slower winter months.

## Quickstart

```bash
cd quest-2-business-forecast
pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m src.run_forecast
```
