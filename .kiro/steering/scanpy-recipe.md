# Steering — Canonical Scanpy recipe

The pipeline implements one recipe.  Do not branch.  Do not switch
methods to chase a number.

```
filter_cells(min_genes=200) → calculate_qc_metrics
  → normalize_total(target_sum=1e4) → log1p
  → highly_variable_genes(n_top_genes=2000)
  → scale(max_value=10) → pca(n_comps=50)
  → harmony(batch_key='donor') → neighbors(k=15) → leiden(resolution=0.5)
  → rank_genes_groups (naive Wilcoxon, log1p-CPM)
  → pseudobulk_de (per-donor mean → Welch t → BH FDR)
```

- All seeds = 0.
- Threads pinned to 1 BEFORE numpy import.
- DEG significance threshold: adj_p < 0.05 AND |log2fc| > 0.25 (both arms).
- The two arms must consume the **same** processed AnnData — they only differ in aggregation.
