# External data templates for Crop Yield Decision Support

These templates contain headers only. **No sample prices, costs or water values are fabricated.**

## 1. AGMARKNET market prices
File: `agmarknet_prices_template.csv`
Rename the prepared file to `data/agmarknet_prices.csv`.
Required fields:
- `State`, `District`, `Commodity`, `Arrival_Date`, `Modal_Price`, `Price_Unit`
- Optional descriptive fields: `Market`, `Variety`
- Use explicit units such as `INR per quintal` or `INR per kg`. The notebook converts quintal to kg (1 quintal = 100 kg).
- Use market-reported modal price, not min/max price. The notebook averages available daily modal-price observations within the matching district and fiscal year.

Source: Government of India, AGMARKNET daily mandi prices via OGD Platform:
https://data.gov.in/catalog/current-daily-price-various-commodities-various-markets-mandi

## 2. Cost of cultivation
File: `cost_of_cultivation_template.csv`
Rename the prepared file to `data/cost_of_cultivation.csv`.
- `Year` may be `2021` or `2021-22`; it is interpreted as the Indian fiscal year starting in that year.
- `Cost_Concept` must be one of `A2`, `A2+FL`, or `C2`.
- `Cost_INR_per_Hectare` must be INR per hectare.
- The official cost estimates are often state-level. The notebook matches costs by state + crop + fiscal year + cost concept; it does not pretend state-level costs are district-level costs.

Source: Government of India, Directorate of Economics & Statistics:
https://desagri.gov.in/document-report-category/cost-of-cultivation-production-estimates/

## 3. Crop water requirement
File: `crop_water_requirement_template.csv`
Rename the prepared file to `data/crop_water_requirement.csv`.
- Include `State` and `District` when available. Blank location means a general reference, which is excluded by default.
- Distinguish `Total_Water_Requirement_mm` from `Irrigation_Water_Requirement_mm`; do not interchange them.
- Record `Season`, `Irrigation_Method`, source and source year.
- Use a single matching irrigation method or carefully document how multiple methods were handled.

Government reference for selected crops and irrigation methods (not a complete district-level dataset):
https://sansad.in/getFile/annex/256/AS110.pdf?source=pqars

## Interpretation safeguards
- Price and cost data must share an Indian fiscal year (April–March); otherwise the notebook refuses to calculate net return.
- Net return is gross revenue minus the selected official cost concept. It is an estimate, not guaranteed farmer profit; it excludes any expenses not represented in that cost measure and depends on grade, variety, market, moisture, transport and sale timing.
- Price observations are market-reported, and the district names in the historic ICRISAT dataset may follow older district boundaries. Review name mapping manually.
- Water productivity is kg/ha per mm of the selected total crop water requirement. It is a comparative indicator, not a full irrigation-cost or drought-risk model.
