# Calorie Tracker: Food Search Ranking & Default Units

_2 Dec 2026_

## Summary

Packaged foods now default to the serving size when Open Food Facts has no pack weight. In a test on the laptop, 1 pack of Lay's Magic Masala logged as 1 serving: 40 g = 212.4 kcal. The app also shows a short note explaining the switch.

## How the app picks the best match

The search happens in three steps:

1. **Check our own database first.** The app compares the search text against each saved food's brand plus name and gives each one a similarity score from 0 to 1 (`word_similarity` in Neon). If the best score is 0.6 or higher, it uses that result and stops. The first time someone searches for Lay's there's nothing saved yet, so it goes to step 2.
2. **Ask Open Food Facts.** It searches Open Food Facts, which ranks products by how well their text matches. Products with Indian barcodes (starting with 890) are moved to the front. For each barcode, the app fetches the full product record. Anything without calories is dropped, and the rest are saved to Neon.
3. **Search our own database again**, now including those new products. Results are ranked by:
   - similarity score, highest first;
   - then products that pass the calorie check (calories roughly equal 4 × protein + 4 × carbs + 9 × fat);
   - then shorter names.

## Worked example: Lay's Magic Masala

| Product (brand + name) | Score | Why |
|---|---|---|
| Pepsico Lay's magic masala | 1.00 | Every searched word (Lay's, Magic, Masala) appears in that order. |
| Lay's Lays Magic Masala | 0.89 | Matching drops punctuation, so "Lay's" is read as "lay" + "s". "Lays" in the name is one word, so it's a slightly weaker match. |
| Lay's India's Magic Masala (and similar) | 0.76 | The extra word "India's" breaks the run of matching words. |

**Known weak spot:** the ranking looks only at name similarity, not at how complete the data is. The top match has no pack weight, while a slightly lower-scoring product might have one. A possible fix is to rank the product with a pack weight higher when scores are close. Not built yet.

## Default unit rule

The unit picker starts on the first of these that the food has:

1. **pack**, if the pack weight is known;
2. otherwise **serving**;
3. otherwise the food's own unit (for example, idli);
4. otherwise **grams**.

If someone asks for "pack" and the weight is missing, the app counts by serving instead and shows a note. The quantity carries over, so 2 packs become 2 servings. If the food has no units at all, it asks for grams rather than guessing.

## Test results

- **Lay's Magic Masala, 1 pack:** no pack weight on Open Food Facts, so it fell back to 1 serving = 40 g = 212.4 kcal, 2.6 g protein, 0.6 g sugar, 13.2 g fat.
- **Idli, 2 idlis:** 50.2 g = 69 kcal, 2.3 g protein, 0.1 g sugar, 0.2 g fat (unchanged).

## Code changes

- `services/db.py`: new `default_unit` and `resolve_unit` functions.
- `scripts/test_lookup.py`: shows the default unit and uses the fallback.
- `services/off_api.py` (earlier fix): the search no longer filters by country, which Open Food Facts rejects with a 400 error; Indian barcodes are ranked first instead.
