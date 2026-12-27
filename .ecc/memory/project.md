# Mémoire de projet vérifiable

- Reprise cours du 8 novembre 2026 : `docs/quote-recovery-2026-11-08.md`.
  Une quarantaine inchangée sans observation secondaire doit être réexaminée
  sur une nouvelle observation primaire exacte ; une panne secondaire n'est
  pas une contradiction actuelle. Les incidents historiques restent conservés,
  sans déclaration de résolution ou de validation multisource.

Date : 2026-10-06. État de reprise observé : commit Nour
`ca350006e738bdb6e48820ebcd5d9f1b52b19c92`, publication Actions
`37391634686` réussie. Revalider ces références lors d'une prochaine reprise.

- Principal : lecture seule. Nour : développement et publication autorisés.
- Source de vérité des réponses : rapport Nour daté, pas le score du principal.
- JET S1 2026 : RNPG rapproché avec réserves, voir
  `docs/financial-reconciliation-2026-10-05.md` et `docs/batches/2026-10-05-JET.md`.
  Ne pas réintroduire l'ancien blocage ni convertir le RNPG S1 en PER annuel.
- CASH : les changements de capital non rapprochés bloquent les ratios concernés.
- M2M : les réserves d'examen limité ne sont pas une contradiction arithmétique.
- AGMA, Salafin, Eqdom : unités, provisions et capitaux propres contrôlés
  séparément; références documentaires et ratios disponibles sont deux compteurs.
- MASI : l'historique de cours commence au 02/01/2023; le score prospectif
  n'est archivé que depuis octobre 2026. Pas d'historique de scores reconstitué.
- Code canonique du score : `nour-quant-v1`; aucune validation prédictive.
- Questions au LLM : explication seule, aucune modification de calcul ni ordre.

- Lot comptable du 26 octobre 2026 : voir `docs/accounting-methods-2026-10-26.md`
  et `knowledge/accounting_methods.json`. Les comptes consolidés ne sont pas
  tous IFRS. HPS 2025 comptabilise sa R&D en charges ; ADI est en normes
  marocaines ; RDS et Wafa Assurance décrivent des changements de méthode et
  des comparatifs à distinguer. Les preuves portent sur des pages et périodes
  sélectionnées, pas sur une certification de tout le dossier.
- Après chaque tâche : appliquer `docs/agent-learning.md`, conserver les preuves
  et les régressions dans Git, puis relire ces leçons à la prochaine reprise.
- Lot du 27 octobre 2026 : `docs/accounting-methods-2026-10-27.md`. Dix revues
  supplémentaires : six banques, Sanlam, AFMA, Immorente et Balima. Distinguer
  IFRS 17 par assureur, juste valeur et coût historique par foncière. AGMA reste
  à approfondir : son PDF recueilli ne fournit pas la note recherchée.
  `tools/prepare_accounting_review.py` prépare les sources par lots de douze
  maximum, sans promotion de faits. Le workflow dédié est manuel, en lecture
  seule et sans modèle IA ; aucune récurrence payante n'est activée.

Cette mémoire est un aide-mémoire, jamais une preuve autonome. Lire les tests,
sources et réserves actuels avant d'utiliser un chiffre. Ne pas y stocker des
conversations privées, identifiants ou clés API.

- Lot financier du 6 novembre 2026 : `docs/financial-completion-2026-11-06.md`.
  CA annuels complétés, distinction CA/produits HPS et CSR, précision RNPG et
  capitaux, provenance émetteur TQA distincte. ADH croissance et TQA multiple
  de dette restent suspendus pour comparabilité non établie. Les montants restent
  lisibles. Rejeu métier préserve les ajouts récents ; quarantaine et structure
  des fiches corrigées. Inventaire des 80 sociétés et avant/après dans le dossier.

Préférence d’interface confirmée le 19 octobre 2026 : alléger les mentions des
fournisseurs de marché et centraliser les attributions dans Sources ; conserver
les collecteurs, la provenance exacte et les réserves dans les données. Les
logos servent à identifier les sociétés, sans partenariat implicite. Ne jamais
utiliser le logo d’une société étrangère simplement parce qu’un fournisseur le
relie au ticker local. Une image non confirmée laisse le sigle affiché.
Les miniatures TradingView de 18 px peuvent être des pictogrammes génériques :
utiliser les variantes détaillées explicitement déclarées et vérifier leur rendu.

Le 19 octobre 2026, la collecte Nour passe à chaque heure de 09:45 à 17:45
en jours ouvrés (Africa/Casablanca), avec les éditions 09:45, 12:45, 16:00
et le contrôle 17:15 conservés. Une actualisation horaire ne remplace pas les
briefings archivés ; un relevé provisoire ne devient pas une clôture.

- Complément du 8 novembre : distinguer un prix OHLC concordant d'un volume
  contesté. `price_observation` et `quote_valuation` rendent le prix daté et ses
  ratios consultables sans valider les quantités, statistiques ou scores. Les
  diagnostics de contexte IA sont limités au titre avec compteurs globaux,
  erreurs et réserves conservés ; plafond de 40 000 octets inchangé.

- Rapprochement MS Screener du 9 novembre : `docs/screener-reconciliation-2026-11-09.md`
  et `docs/screener-primary-review-2026-11-09.json`. La comparaison secondaire
  est séparée des faits et des scores. Le registre de codes est impératif :
  SNA Nour = Sonasid = SID source, STK Nour = Stokvis = SNA source. Les références
  externes document/page sans URL ni empreinte ne certifient pas le PDF.
  ADI 2,9x emploie une autre définition de trésorerie ; la réserve de dette
  reste ouverte. La croissance arithmétique ADH ne prouve pas la comparabilité
  à méthodes constantes. La collecte planifiée conserve le dernier succès daté
  en cas de panne et ne modifie jamais automatiquement les montants canoniques.

- Reprise de publication du 21 novembre : `docs/publication-recovery-2026-11-21.md`.
  Un symbole source hors référentiel (NRJ) bloquait les clôtures après le
  13 novembre. Le mode strict conserve son refus ; la voie partielle isole
  les codes exclus et publie seulement les lignes contrôlées, sans certifier
  les agrégats. Les conflits et séances manquantes ne sont pas résolus par
  cette reprise. Vérifier la publication distante dans le dossier de reprise.

- Introduction LAPROPHAN du 27 novembre : `docs/laprophan-integration-2026-11-27.md`.
  LPH, ISIN MA0000012882, cotation depuis le 25 novembre ; univers Nour de 81.
  Historique initial sur deux séances, repris du principal en lecture seule
  avec commit/empreintes et OHLC recoupés au texte des bulletins officiels.
  Le prix public 341 MAD n’est pas une clôture et les 17 315 725 titres après
  IPO ne constituent pas un dénominateur annuel. Seuils techniques inchangés.
  Les compteurs de couverture suivent le référentiel ; logo non confirmé.

- Reprise LPH / PR #45 : contrôle navigateur du sigle sans logo corrigé ;
  une nouvelle observation intraday fournit une preuve liée au snapshot de
  81 titres. Voir le dossier LPH et la leçon unverified_issuer_logo_browser_contract.

- Actualisation du 26 décembre : `docs/refresh-2026-12-26.md`. Reprise du
  principal figé en lecture seule, ajout de séances absentes sans écrasement,
  faits complémentaires sous contrôle documentaire. Les tests ne doivent pas
  figer CMT éternellement dans son état temporaire de reprise récente.

- Reprise 26–27 décembre 2026 : voir `docs/refresh-2026-12-26.md`.
  Les seuils de reprise évoluent, les tests de collecte préservent les
  candidats et les éditions sans focus ; une synthèse de titre ne transporte
  pas le catalogue de secteurs entier. Nouvelle cotation : valider ISIN,
  date, provenance et statut ; ne pas hériter des cours/comptes d'un
  émetteur radié. Le principal reste exclusivement en lecture seule.
