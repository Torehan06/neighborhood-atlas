# Analysis workspace

Open **Analysis** from the home page, or use the all-cities link in a city's Explore tab. The workspace runs in the browser. Switching cities retains selected rows and compatible filters. Select a city with the Compare button, a district by switching the geography selector, or a neighbourhood from the map or table. Choose **→ A** to move the comparison baseline. Saved views use local storage. Share copies the current settings and identifiers into the URL fragment. Large selections can exceed the link length accepted by messaging services.

## Reading the results

- The main sample is one city at the chosen level. All mapped units are included initially. Districts are the source's grouping, which may be a borough, commune or other statistical area. The district selector is hidden for cities with only one group.
- Group and city rows summarize constituent units, including for counts. These are **unit averages or medians**, never official totals. Area and population weights apply to means, excluding zero or missing weights. Each metric excludes its own missing values. The city benchmark always uses the full city. A population-weighted mean of a count describes the unit of a typical resident.
- Search and district selection restrict the sample. Numeric filters use inclusive endpoints on untransformed values after denominator choice. Percentile filters use the whole city at the chosen level before filtering. Ties get half credit. Display normalization uses that same reference, with population standard deviation for z-scores. A constant series has no z-score.
- Amenity counts are mapped locations inside a unit. Rates divide each unit's count by its area or population in thousands before summarizing. Changing denominators clears amenity filters. Local census fields are scoped by city. Switching cities drops local fields and their rules. A missing value never becomes a zero. Consult the city notes for coverage and estimates.
- Similarity uses the selected baseline in the current city and at the current level. Columns plus X define the features. The distance is the square root of the weighted mean squared difference of city z-scores. Set a weight to zero to omit a feature. A missing or constant required feature prevents a match. Smaller distances mean closer matches.
- Rankings and the optional top limit apply before plotting or exporting. Bars and map legend ranges add a filter using the observed raw endpoints. Map colours use equal-width or quantile classes. Clipping compresses the outer 2% on each end visually. It leaves statistical values intact. Grey areas lack values, dim areas fall outside the selection. The box spans the interquartile range with min/max whiskers. Matrix cells use pairwise complete observations and open the corresponding scatter plot. Pearson correlations require three pairs and nonzero variance. They do not imply causation.
- History uses the selected units and the published election series, with unweighted means for each event and explicit observation counts. Ankara uses registered voters. Different ballots, methods, coverage and estimated geographic allocations limit interpretation. A missing series entry is excluded. These are event comparisons, not a continuous time series or official election totals.
- Comparison rows use raw values, even when the chart is standardized. Differences require matching levels. Relative differences require a positive baseline and exclude temperature anomalies and elevation. Boundaries, unit size and source dates can change the meaning of a difference. Validate each source before drawing conclusions.
- The rankings CSV covers the filtered ranking across all pages. The comparison CSV covers selected rows across cities, relative to its first row. Both include source and scaling context.

## Checks and rollback

After the normal build, run `node pipeline/lab_stats.mjs` and `node pipeline/lab_browser.cjs`. The latter needs Chrome and playwright-core on Node's module path. It serves the build on loopback and blocks external requests. Run the existing strict locale, data sanity, payload and build verification checks as well.

The entry links are separate from the standalone workspace and statistical module. Revert the entry commit to remove discovery while preserving saved links. Revert the workspace and then statistics commits to remove the feature completely. No production data files are rewritten by the workspace.

## Refining a sample

Empty range rules are inactive. Chart selections intersect the current rules even in Any mode. Remove a range with its chip, or reset filters to retain the pins and chart settings. Top-N metric rankings exclude missing scores. Full tables still include missing rows.

Choose Spearman for rank association in scatter and matrix views. Each pair uses its own complete sample with tied ranks averaged. Constant metrics have no defined correlation or z-score. Displayed normalization also applies to the inputs of the correlation.

The history view can restrict the sample to units observed at every displayed event. This keeps membership fixed but may exclude much of the city. The history CSV includes event labels, sample sizes, exclusions from the current selection and source. A stable sample does not harmonize election boundaries or contests.
