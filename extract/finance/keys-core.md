Only these keys. Leave out what the documents do not print.

| key | meaning | printed as, for example |
|---|---|---|
| `expense` | total expenses of the income statement (Erfolgsrechnung, Laufende Rechnung, compte de résultats, compte de fonctionnement, conto economico, gestione corrente): the grand total as printed, not a balanced total that contains the result | Total Aufwand, Total des charges, Totale spese |
| `revenue` | total revenues of the same table | Total Ertrag, Total des revenus, Totale ricavi |
| `result` | result of the year for the whole commune: the bottom line of the staged statement when there is one, otherwise the surplus or deficit of the whole income statement | Gesamtergebnis Erfolgsrechnung, Ertragsüberschuss / Aufwandüberschuss, Excédent de revenus / de charges, Avanzo / Disavanzo d'esercizio |
| `result_general` | result of the tax-funded general budget, when printed apart from the whole commune | Ergebnis Allgemeiner Haushalt, Ergebnis ohne Spezialfinanzierungen, steuerfinanzierter Haushalt |

Whole commune or general budget: many communes, in Aargau most, close the Einwohnergemeinde in function 9 (`9990 Abschluss`, `Ertragsüberschuss` / `Aufwandüberschuss`) and each special financing or Eigenwirtschaftsbetrieb (Wasserversorgung, Abwasserbeseitigung, Abfallwirtschaft) on its own, through Einlagen in / Entnahmen aus Spezialfinanzierungen. That closing, and a Rechnungsabschluss or Gesamtergebnis der Einwohnergemeinde printed beside a separate Gesamtergebnis der Eigenwirtschaftsbetriebe, is `result_general` (`"scope":"general"`), whatever its heading says. `result` is a figure printed for the whole commune including them (Gesamthaushalt, Gesamtergebnis inklusive Spezialfinanzierungen, a consolidated total); never add the parts up.
| `invest_out` | gross investment expenditure | Investitionsausgaben, Bruttoinvestitionen, Dépenses d'investissement, Uscite per investimenti |
| `invest_in` | investment receipts | Investitionseinnahmen, Recettes d'investissement, Entrate per investimenti |
| `invest_net` | net investment | Nettoinvestitionen, Ergebnis Investitionsrechnung, Investissements nets, Onere netto per investimenti |
| `self_financing` | self-financing as printed in the financing statement (Finanzierung, Gesamtrechnung, Finanzierungsausweis), where it and net investment give the financing result; never the cash-flow statement's Geldfluss aus betrieblicher Tätigkeit / flux de trésorerie / flusso di liquidità, which also holds changes in working capital. A line called Cashflow counts only in that place of the financing statement | Selbstfinanzierung, Autofinancement, Marge d'autofinancement, Autofinanziamento |
| `financing_result` | financing surplus (+) or shortfall (−) | Finanzierungsergebnis, Finanzierungsüberschuss / -fehlbetrag, Excédent / insuffisance de financement, Risultato totale / globale |
| `tax_rate` | the commune's tax rate for the year as printed (115 for 115 %, 1.65 for a factor; natural persons if split): the rate that applies or is proposed, not an arithmetic or hypothetical one | Steuerfuss, Steueranlage, Coefficient d'impôt, Taux d'imposition, Moltiplicatore politico |
