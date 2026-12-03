Only these keys. Leave out what the documents do not print.

Headline figures:

| key | meaning | printed as, for example |
|---|---|---|
| `expense` | total expenses of the income statement (Erfolgsrechnung, Laufende Rechnung, compte de résultats, compte de fonctionnement, conto economico, gestione corrente): the grand total as printed, not a balanced total that contains the result | Total Aufwand, Total des charges, Totale spese |
| `revenue` | total revenues of the same table | Total Ertrag, Total des revenus, Totale ricavi |
| `result` | result of the year for the whole commune: the bottom line of the staged statement when there is one, otherwise the surplus or deficit of the whole income statement | Gesamtergebnis Erfolgsrechnung, Ertragsüberschuss / Aufwandüberschuss, Excédent de revenus / de charges, Avanzo / Disavanzo d'esercizio |
| `result_general` | result of the tax-funded general budget, when printed apart from the whole commune | Ergebnis Allgemeiner Haushalt, Ergebnis ohne Spezialfinanzierungen, steuerfinanzierter Haushalt |
| `invest_out` | gross investment expenditure | Investitionsausgaben, Bruttoinvestitionen, Dépenses d'investissement, Uscite per investimenti |
| `invest_in` | investment receipts | Investitionseinnahmen, Recettes d'investissement, Entrate per investimenti |
| `invest_net` | net investment | Nettoinvestitionen, Ergebnis Investitionsrechnung, Investissements nets, Onere netto per investimenti |
| `self_financing` | self-financing as printed in the financing statement (Finanzierung, Gesamtrechnung, Finanzierungsausweis), where it and net investment give the financing result; never the cash-flow statement's Geldfluss aus betrieblicher Tätigkeit / flux de trésorerie / flusso di liquidità, which also holds changes in working capital. A line called Cashflow counts only in that place of the financing statement | Selbstfinanzierung, Autofinancement, Marge d'autofinancement, Autofinanziamento |
| `financing_result` | financing surplus (+) or shortfall (−) | Finanzierungsergebnis, Finanzierungsüberschuss / -fehlbetrag, Excédent / insuffisance de financement, Risultato totale / globale |
| `tax_rate` | the commune's tax rate for the year as printed (115 for 115 %, 1.65 for a factor; natural persons if split): the rate that applies or is proposed, not an arithmetic or hypothetical one | Steuerfuss, Steueranlage, Coefficient d'impôt, Taux d'imposition, Moltiplicatore politico |

Staged result (HRM2 only), when the table prints these lines. Match each line by its printed words and by the arithmetic below, never by how a key name sounds: German `Operatives Ergebnis` and French `Résultat opérationnel` are stages 1 + 2, while Italian `Risultato operativo` is stage 1.

| key | stage | printed as |
|---|---|---|
| `stage_activity` | 1 | Ergebnis aus betrieblicher Tätigkeit, Betriebliches Ergebnis, Résultat de l'activité d'exploitation, Résultat d'exploitation, Risultato operativo, Risultato dell'attività operativa |
| `stage_finance` | 2 | Ergebnis aus Finanzierung, Finanzergebnis (not the headline Finanzierungsergebnis), Résultat provenant de financements, Résultat financier, Risultato finanziario |
| `stage_ordinary` | 1 + 2 | Operatives Ergebnis, Résultat opérationnel, Risultato ordinario |
| `stage_extraordinary` | 3 | Ausserordentliches Ergebnis, Résultat extraordinaire, Risultato straordinario |

`stage_activity` + `stage_finance` = `stage_ordinary`, and `stage_ordinary` + `stage_extraordinary` = `result`. `check-rows` rejects `stage_activity` and `stage_ordinary` swapped.

By nature, when a table of the whole income statement prints the two-digit groups: `n30` … `n39` for expenses and `n40` … `n49` for revenues, the key being `n` plus the printed two-digit group number (`30` Personalaufwand, `31`, `33`–`39`, `40`–`49` in HRM2 — `32` is federal-only and absent in communes, while `37`/`47` Durchlaufende Beiträge do exist; in HRM1 `32` Passivzinsen exists and `34`–`38`/`42`–`48` have different meanings). Take the number printed by the group, whatever the label, and set `std` accurately so HRM1 and HRM2 codes are never conflated. Watch credit-negative layouts (e.g. LU/ZH HRM2) where `40`–`49` (or `30`–`39`) print negative — record positive magnitudes (unless a group itself has a genuine negative net balance), and in balanced HRM1 tables do not extract `n48` if it rolls in the deficit balancing entry (`489 Aufwandüberschuss`).

By function, when a table prints totals for the ten standard HRM1/HRM2 functions `0` to `9` (`0` Allgemeine Verwaltung / Administration générale / Amministrazione generale, `1` Öffentliche Ordnung und Sicherheit / Ordre et sécurité publics / Ordine pubblico e sicurezza, `2` Bildung / Formation / Formazione, `3` Kultur, Sport, Freizeit, Kirche, `4` Gesundheit / Santé / Sanità, `5` Soziale Sicherheit or Soziale Wohlfahrt / Prévoyance or Sécurité sociale / Sicurezza sociale, `6` Verkehr / Transports or Trafic / Trasporti, `7` Umweltschutz und Raumordnung / Protection de l'environnement / Protezione dell'ambiente, `8` Volkswirtschaft / Économie publique / Economia pubblica, `9` Finanzen und Steuern / Finances et impôts / Finanze e imposte): `f0_exp` … `f9_exp` for expenses, `f0_rev` … `f9_rev` for revenues, and `f0_net` … `f9_net` for printed net expenditure (Nettoaufwand `+`, Nettoertrag `-`; copy only when printed, never compute `exp - rev`). Verify BOTH the `0`–`9` numbers AND the labels: skip cantonal/local groupings such as VD MCH1 directions `1`–`8` (`1 Administration générale`, `2 Finances`…), LU HRM2 `Aufgabenbereiche` (`1`–`5` or `101`…), and TI local `dicasteri` (`1`–`7`) — though TI MCA2 `Classificazione istituzionale` / `Dicastero` IS valid when its `0`–`9` rows match the ten standard functions above.

Balance sheet, accounts only (year-end balances, positive magnitudes even when credit-negative Passiven print with a minus sign as in some ZH/TG exports): match by the **group subtotal label**, never bare codes alone — in classic 1981 HRM1 (`VS`, `TI`), `10` is only liquid assets, `14` only tangible assets, and `20` only current payables; in VD MCH1 accounts are `91`/`92`:
- `assets_financial`: Finanzvermögen / Patrimoine financier / Beni patrimoniali (HRM2 `10`, incl. both current and non-current FV if split into Umlauf-/Anlagevermögen; HRM1 `10` or subtotal of `10`–`13`).
- `assets_admin`: Verwaltungsvermögen / Patrimoine administratif / Beni amministrativi (HRM2 `14`; HRM1 `11` in ZH/LU or subtotal of `14`–`17` in classic HRM1).
- `balance_total`: Total Aktiven / Total Passiven / Bilanzsumme / Total de l'actif / Totale attivo (grand balance-sheet total).
- `liabilities`: Fremdkapital / Capitaux de tiers / Capitale di terzi (HRM2 `20`, incl. `209` SF/Fonds im FK; HRM1 `20` or subtotal of `20`–`25`, excluding separate `22`/`28` Spezialfinanzierungen).
- `equity`: Eigenkapital / Capital propre / Capitale proprio (HRM2 total `29`, incl. `290` SF im EK, reserves, and `299` Bilanzüberschuss/-fehlbetrag — NOT `299` alone; HRM1 `23` in ZH/LU or `29` in VS/SG/TI).
- `net_debt`: Total Nettoschuld (`+`) or Nettovermögen (`-`) in CHF (Dette nette / Fortune nette, Debito netto / Sostanza netta) when printed as a total CHF figure (e.g. under Finanzkennzahlen / Bilanzübersicht; omit if only a per-capita figure is printed).

The tables by nature and by function are wanted, not optional; when a document does not print one, declare it in `absent` with the pages you inspected. For each year, look for the table by nature (Artengliederung, Sachgruppen, Artensicht, Erfolgsausweis with the groups 30 to 49, par nature, per genere di conto) and the table by function (Funktionale Gliederung, Zusammenzug nach Funktionen, par fonction or par tâche, classificazione funzionale). Each is usually one page of the main document. Leave these keys out only when the document has no such table.
