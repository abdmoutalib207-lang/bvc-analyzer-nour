"""Pre-render full market site: charts, rows and links work with scripts disabled."""
import csv
import html
import json
import math
import re
from pathlib import Path

from .bi_view import financial_dashboard, semester_chart
from .briefing import market_relevant
from .market_view import market_panel, closing_summary
from .chart_view import navigation, explorer_footer
from .fundamental_view import panel as fundamental_explorer, export_csv as export_fundamentals_csv
from .issuer_view import issuer_heading, issuer_snapshot, financial_history, documentary_status
from .source_view import market_sources
from .company_identity import company_logo, logo_credits, validate_catalog
from .macro_view import markets_html, radar_html, feed_health_html
from .research_view import panels as research_panels, teaser as research_teaser, page_body as research_body
from .assistant import panel as assistant_panel, export as export_assistant
from .quote_view import quote_view, quote_clocks, date_label


def esc(value):
    return html.escape(str(value if value is not None else "—"), quote=True)


def number(value, digits=2):
    if value is None:
        return "—"
    return f"{float(value):,.{digits}f}".replace(",", " ").replace(".", ",")


def quality(bar):
    try:
        if not float(bar["l"]) <= float(bar["c"]) <= float(bar["h"]):
            return "Clôture hors fourchette"
        if not float(bar["l"]) <= float(bar["o"]) <= float(bar["h"]):
            return "Ouverture hors fourchette"
    except (ValueError, TypeError, KeyError):
        return "Ligne invalide"
    return ""


def chart_data(bars):
    output = []
    for b in bars:
        if isinstance(b, (tuple, list)) and len(b) == 3:
            output.append(b)
        elif (isinstance(b, dict) and b.get("d") and b.get("v") is not None
              and b.get("c") is not None and not quality(b)
              and all(isinstance(b[k],(int,float)) and not isinstance(b[k],bool) and math.isfinite(b[k]) for k in ("c","v"))
              and b["c"] > 0 and b["v"] >= 0):
            output.append([b["d"], b["c"], b["v"]])
    return output


def svg_chart(bars):
    points_data = chart_data(bars)
    if not points_data:
        return '<div class="fallback" role="status">Historique de cours indisponible pour ce titre.</div>'
    close = [float(x[1]) for x in points_data]
    low, high = min(close), max(close)
    span = high - low or 1
    pts = " ".join(f"{53+820*i/max(1,len(close)-1):.1f},{219-193*(v-low)/span:.1f}" for i, v in enumerate(close))
    volume_max = max((float(x[2]) for x in points_data), default=1) or 1
    every = max(1, (len(points_data) + 99) // 100)
    volumes = "".join(
        f'<rect x="{53+820*i/max(1,len(close)-1):.1f}" y="{301-52*float(x[2])/volume_max:.1f}" width="{max(1,820/len(close)*every-1):.1f}" height="{52*float(x[2])/volume_max:.1f}" fill="#376754"/>'
        for i, x in enumerate(points_data) if i % every == 0
    )
    grid = "".join(f'<line x1="53" x2="873" y1="{27+i*64}" y2="{27+i*64}" stroke="#28434a"/><text x="4" y="{31+i*64}">{number(high-span*i/3, 0)}</text>' for i in range(4))
    return (f'<svg viewBox="0 0 900 330" role="img" aria-label="Cours de clôture de {len(close)} séances et volumes">'
            '<defs><linearGradient id="fade" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#a7df80" stop-opacity=".24"/><stop offset="1" stop-color="#a7df80" stop-opacity="0"/></linearGradient></defs>'
            f'{grid}<polygon points="53,219 {pts} 873,219" fill="url(#fade)"/><polyline points="{pts}" fill="none" stroke="#b4e283" stroke-width="2.7" stroke-linecap="round" stroke-linejoin="round"/><line x1="53" x2="873" y1="246" y2="246" stroke="#28434a"/>{volumes}'
            f'<text x="53" y="322">{esc(points_data[0][0])}</text><text x="762" y="322">{esc(points_data[-1][0])}</text><text x="7" y="272">VOL.</text></svg>')


def shell(title, body, style, script):
    prefix = '../' if 'href="../index.html"' in body else ''
    bi_style = f'<link rel="stylesheet" href="{prefix}bi.css">' if 'data-bi-dashboard' in body else ''
    return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#08121b"><title>{esc(title)} · BVC Analyzer Nour</title><style>{style}</style>'
            f'<link rel="stylesheet" href="{prefix}assistant.css">{bi_style}</head><body>'
            f'{body}{assistant_panel(prefix)}<script>{script}</script>'
            f'<script src="{prefix}research.js" defer></script>'
            f'<script src="{prefix}diagnostics.js" defer></script>'
            f'<script src="{prefix}assistant-domains.js" defer></script>'
            f'<script src="{prefix}assistant-query.js" defer></script>'
            f'<script src="{prefix}assistant.js" defer></script></body></html>')


def header(back, snapshot):
    prefix='../' if back.startswith('../') else ''
    return (f'<header class="top"><a class="brand" href="{back}"><span class="mark">N</span><span>BVC Analyzer Nour<small>MOTEUR INDÉPENDANT · SANS NLP</small></span></a>'
            f'<nav class="topnav" aria-label="Navigation"><a href="{prefix}index.html">Marché</a><a href="{prefix}briefing.html">Briefing</a><a href="{prefix}recherche.html">Laboratoire</a><a href="{prefix}metiers.html">Métiers</a><a href="{prefix}sources.html">Sources</a><a href="{prefix}macro.html">Macro / International</a><a href="{prefix}actualites.html">Actualités</a><a href="{prefix}anomalies.html">Surveillance</a></nav>'
            f'<span class="topbadge">Dernières données · {esc(snapshot[:10])}</span></header>')


def graph(bars, label="1A", indicator_since=None):
    data = chart_data(bars)
    default = data[-252:]
    if not data:
        return '<div id="plot" class="chart">' + svg_chart(default) + '</div>'
    controls = ''.join(f'<button type="button" data-period="{p}" aria-pressed="{str(p=="252").lower()}">{txt}</button>' for p, txt in [('21', '1M'), ('63', '3M'), ('126', '6M'), ('252', label), ('756', '3A'), ('all', 'Tout')])
    # Only trustworthy complete OHLCV bars are exposed to interactive candles
    # and indicators. The pre-rendered close/volume SVG remains the fallback.
    valid = [b for b in bars if quality(b) == "" and all(
        isinstance(b.get(k), (int, float)) and math.isfinite(b[k])
        for k in ('o', 'h', 'l', 'c', 'v')) and b['l'] > 0 and b['v'] >= 0]
    json_data = json.dumps([[b[k] for k in ('d', 'o', 'h', 'l', 'c', 'v')] for b in valid],
                           ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    indicators = ''.join(f'<button type="button" data-indicator="{key}" aria-pressed="{str(key=="volume").lower()}">{text}</button>'
                         for key, text in [('sma20','MM20'),('sma50','MM50'),('sma200','MM200'),
                                           ('ema20','EMA20'),('ema50','EMA50'),('bands','Bollinger'),
                                           ('rsi','RSI 14'),('macd','MACD'),('atr','ATR Wilder'),('volume','Volumes')])
    mode = ''.join(f'<button type="button" data-chart-type="{key}" aria-pressed="{str(key=="line").lower()}">{text}</button>'
                   for key, text in [('line','Courbe'),('candles','Bougies')])
    notice = (f'{len(bars)-len(valid)} séance(s) OHLCV incohérente(s) écartée(s) du graphique interactif. '
              if len(valid) != len(bars) else '')
    return (f'<div class="chart-root" data-chart-root data-indicator-since="{esc(indicator_since or "")}" data-invalid-count="{len(bars)-len(valid)}">'
            '<div class="chart-toolbar chart-primary"><div class="chart-presets" role="group" aria-label="Disposition du graphique">'
            '<button type="button" data-chart-preset="price">Prix</button><button type="button" data-chart-preset="trend">Tendance</button>'
            '<button type="button" data-chart-preset="momentum">Momentum</button></div>'
            f'<div class="chart-mode" role="group" aria-label="Type de graphique">{mode}</div>'
            '<div class="chart-appearance"><button type="button" data-chart-theme aria-pressed="false">Fond clair</button>'
            '<button type="button" data-chart-export>Exporter SVG</button></div></div>'
            f'<div class="chart-toolbar"><div class="periods" role="group" aria-label="Période du graphique">{controls}</div></div>'
            '<details class="chart-settings"><summary>Indicateurs & réglages</summary>'
            f'<div class="chart-toolbar"><div class="indicators" role="group" aria-label="Afficher les indicateurs techniques">{indicators}</div></div>'
            '<p class="fineprint">Ces réglages sont conservés sur cet appareil, pour vos prochaines consultations.</p></details>'
            '<div class="chart-toolbar chart-drawing-tools" role="group" aria-label="Annotations personnelles">'
            '<button type="button" data-chart-tool="cursor" aria-pressed="true">Curseur</button>'
            '<button type="button" data-chart-tool="level" aria-pressed="false">Niveau horizontal</button>'
            '<button type="button" data-chart-tool="trend" aria-pressed="false">Droite · 2 points</button>'
            '<button type="button" data-chart-undo>Retirer le dernier tracé</button>'
            '<span data-chart-drawing-status role="status" aria-live="polite">Tracés personnels, conservés sur cet appareil.</span></div>'
            f'<div class="chart" id="plot" tabindex="0" aria-label="Graphique de cours, navigation au clavier disponible">{svg_chart(default)}</div>'
            f'<div class="chart-readout" data-chart-readout role="status" aria-live="off">Survolez ou touchez le graphique pour lire la séance.</div>'
            '<div class="chart-toolbar chart-bottom">' + navigation() + '</div>'
            f'<div id="chart-info" class="chart-info">{esc(notice)}{esc(default[0][0])} → {esc(default[-1][0])} · {len(default)} séances</div>'
            + explorer_footer() +
            '<details class="chart-help"><summary>Méthodes et différences entre plateformes</summary>'
            '<p>MM20, MM50 et MM200 : moyennes simples des clôtures. EMA20 et EMA50 : moyennes exponentielles, amorcées par une moyenne simple, coefficient 2 / (période + 1). '
            'RSI 14 : lissage de Wilder sur 14 variations. MACD 12/26/9 : EMA12 − EMA26, signal EMA9 et histogramme MACD − signal. '
            'Bollinger : moyenne 20 ± deux écarts-types de population. ATR Wilder 14 : lissage des amplitudes vraies, avec haut − bas pour la première séance.</p>'
            '<p>Calcul sur tout l’historique chargé avant le zoom. Les périodes comptent les séances disponibles, sans interpolation. '
            'Après une reprise documentée, les indicateurs repartent à zéro. Les cours ne sont pas ajustés aux opérations sur titres : '
            'une différence de source, de date, de profondeur ou d’ajustement peut expliquer un écart avec une autre plateforme. '
            'Le réglage et l’ajout d’un indicateur visuel ne modifient pas le score.</p></details>'
            f'<script type="application/json" id="history-data">{json_data}</script></div>')


def info_card(title, value, suffix=""):
    return f'<article class="kpi"><span>{esc(title)}</span><strong>{esc(value)}</strong>{(" <small>"+esc(suffix)+"</small>") if suffix else ""}</article>'


def collection_panel(health):
    from .publication import collection_view
    view = collection_view(health or {})
    conflicts = view['conflicts']
    rows = ''.join('<tr>' + ''.join(f'<td>{esc(value)}</td>' for value in
        (c.get('symbol'), c.get('session'), ', '.join(c.get('fields') or []),
         json.dumps(c.get('retained'), ensure_ascii=False) if c.get('retained') else 'Non archivée dans cet ancien relevé',
         json.dumps(c.get('observed'), ensure_ascii=False) if c.get('observed') else 'Non archivée dans cet ancien relevé',
         c.get('reason') or 'Observation divergente ; historique conservé, contrôle requis')) + '</tr>' for c in conflicts)
    table = ('<div class="tablewrap"><table><thead><tr><th>Titre</th><th>Séance</th><th>Champs</th><th>Conservé</th><th>Observé</th><th>Motif du refus</th></tr></thead><tbody>' + rows + '</tbody></table></div>') if rows else ''
    return (f'<section class="panel"><h3>Collecte : {esc(view["label"])}</h3>'
            f'<p>Contrôle : {esc(view["checked_at"])} · {esc(view["message"])}</p>{table}'
            '<p class="fineprint">Un run terminé ne signifie pas que toutes les observations ont été intégrées. Aucun conflit n’est résolu par écrasement automatique.</p></section>')


def provenance_panel(values):
    values = values or {}
    return ('<section class="panel"><h3>Provenance des données et de la publication</h3>'
            f'<p>Commit source des données historiques : <code>{esc(values.get("source_snapshot_commit"))}</code></p>'
            f'<p>Commit du générateur : <code>{esc(values.get("generator_commit"))}</code></p>'
            f'<p>Commit de publication : <span data-publication-commit data-generator="{esc(values.get("generator_commit"))}" data-market-hash="{esc(values.get("market_snapshot_sha256"))}">voir le manifeste de l’artefact</span> · <a href="publication.json">manifeste</a> '
            '(disponible après sauvegarde dans le workflow). Une construction locale ne prouve pas le déploiement.</p></section>')


def runtime_panel(runtime, intraday=None):
    if not runtime:
        return ''
    late = (f' · retard estimé {number(runtime.get("delay_minutes"),0)} min'
            if runtime.get("delay_minutes") is not None else '')
    warning = '<p class="banner">Créneau exécuté en retard. Les données reflètent l’heure réelle de collecte, pas l’heure prévue.</p>' if runtime.get('late') else ''
    link = f'<a href="{esc(runtime["run_url"])}" target="_blank" rel="noopener noreferrer">Voir le run GitHub ↗</a>' if runtime.get('run_url') else ''
    live = intraday or {}
    diagnostics = collection_panel(runtime.get('collection')) + provenance_panel(runtime.get('provenance'))
    return (f'<section class="panel"><span class="eyebrow">Exécution indépendante · Casablanca</span><h2>{esc(runtime.get("label"))}</h2>'
            '<p>Collecte toutes les 60 minutes de 09:45 à 17:45, lundi–vendredi (Casablanca). Briefings : 09:45 · 12:45 · 16:00 ; contrôle supplémentaire à 17:15. Les actualisations horaires conservent les éditions archivées. La clôture de 16h reste non confirmée tant que la collecte ne l’a pas validée. GitHub peut retarder ou manquer un déclenchement.</p>'
            f'<p>Créneau attendu : {esc(runtime.get("scheduled_at") or "déclenchement à la demande")}.</p>'
            f'<p>Démarrage réel : {esc(runtime.get("started_at"))}{late}. Page calculée : {esc(runtime.get("built_at"))}. {link}</p>{warning}'
            f'<p>{esc(live.get("notice"))} {"Observation : " + esc(live["observed_at"]) if live.get("observed_at") else ""}</p>'
            + diagnostics + '<p class="fineprint">Les scores et graphiques restent calculés sur les clôtures historiques. Les points provisoires sont séparés. Cette page est mise à jour à chaque publication réussie, sans streaming.</p></section>')


def intraday_line(quote, observed=None):
    if not quote:
        return ''
    return (f'<div class="source-age">Point de séance provisoire : <strong>{number(quote["price"])} MAD</strong>'
            + quote_clocks({'session':quote.get('asof'),'source_datetime':quote.get('source_datetime'),'collected_at':observed})
            + f' · {number(quote["shares"],0)} titres · {number(quote["turnover_mad"],0)} MAD échangés.'
            ' Ne remplace pas la clôture ni le score.</div>')


def recent_table(bars, count=40):
    rows = []
    for b in reversed(bars[-count:]):
        warning = quality(b)
        rows.append(f'<tr><td class="nowrap">{esc(b["d"])}</td><td>{number(b["o"])}</td><td>{number(b["h"])}</td><td>{number(b["l"])}</td><td><strong>{number(b["c"])}</strong></td><td>{number(b["v"],0)}</td><td class="warning">{esc(warning)}</td></tr>')
    return ('<div class="tablewrap"><table><thead><tr><th>Séance</th><th>Ouverture</th><th>Haut</th><th>Bas</th><th>Clôture</th><th>Titres</th><th>Qualité</th></tr></thead><tbody>'
            + (''.join(rows) if rows else '<tr><td colspan="7">Historique absent dans l’archive source.</td></tr>')
            + '</tbody></table></div>')


def detail_page(item, record, fixture, style, script, collection=None):
    from .sector_view import sector_card, quality_card
    symbol = item["symbol"]
    bars = record["candles"]
    first = bars[0]["d"] if bars else "—"
    last = bars[-1]["d"] if bars else "—"
    issues = item["quality"]["issues"]
    listing = record.get('listing') or {}
    listing_html = ''
    if listing:
        listing_html = (
            '<section class="panel" id="introduction"><span class="eyebrow">Nouvelle cotation</span>'
            f'<h2>Première cotation : {esc(listing.get("first_session"))}</h2>'
            f'<p>{esc(symbol)} · ISIN {esc(listing.get("isin"))} · {esc(listing.get("sector"))}.</p>'
            f'<p>{"Cours d’admission" if "admission_price_mad" in listing else "Prix de souscription"} : {number(listing.get("admission_price_mad", listing.get("subscription_price_mad")))} MAD. '
            f'Actions après introduction : {number(listing.get("shares_after_ipo"), 0)}.</p>'
            '<p>Historique depuis la première séance cotée. Les indicateurs et le score restent '
            'soumis aux seuils habituels de profondeur ; aucune séance antérieure n’est reconstituée.</p>'
            f'<p class="fineprint">{esc(listing.get("notice"))}</p>'
            + ('<p><a href="LBV.html">Archive de l’ancienne Label’Vie (LBV)</a></p>' if listing.get('predecessor')=='LBV' else '') +
            f'<p><a href="{esc(listing.get("source_url"))}" target="_blank" rel="noopener noreferrer">'
            'Publication officielle de la Bourse de Casablanca</a></p></section>')
    liq = item["liquidity"]
    cards = ''.join((
        info_card("Nombre de séances", str(len(bars))),
        info_card("Première séance disponible", first),
        info_card("Valeur échangée dernière séance", number(item["day_turnover_mad_actual"],0), "MAD réels"),
        info_card("Médiane valeur échangée 20 séances", number(liq["median_turnover_mad_estimated"],0) if liq["ready"] else "Non fiable", "MAD estimés"),
    ))
    caveat = ('<div class="banner">' + '<br>'.join(esc(reason) for reason in issues[:5]) + '</div>') if issues else ''
    trend = item["trend"]
    tech_cards = ''.join((
        info_card("Moyenne des 20 clôtures", number(trend["ma20"]) if trend["ready"] else "Non calculée", "MAD"),
        info_card("Variation sur 20 séances", (number(trend["change_20_sessions_pct"]) + " %") if trend["ready"] else "Non calculée"),
        info_card("Volatilité annualisée, 20 séances", (number(trend["realized_volatility_20d_pct"]) + " %") if trend["ready"] else "Non calculée"),
        info_card("Titres échangés dernière séance", number(item["day_shares"], 0)),
    ))
    calculated=item.get('fundamental') or {}
    technical=item.get('technical') or {}
    score=item.get('canonical_score') or {}
    tech_extended=''.join((info_card('RSI 14',number(technical.get('rsi14'))),
                           info_card('Moyenne 50 séances',number(technical.get('sma50')),'MAD'),
                           info_card('ATR 14 · moyenne simple',number(technical.get('atr14')),'MAD'),
                           info_card('ATR 14 · Wilder',number(technical.get('atr14_wilder')),'MAD'),
                           info_card('Support 20 séances',number(technical.get('support20')),'MAD'),
                           info_card('Résistance 20 séances',number(technical.get('resistance20')),'MAD'),
                           info_card('Volume / médiane 20 séances',number(technical.get('volume_vs_median20')),'×')))
    financial_details = (f'<p class="fineprint">Périmètre : {esc(calculated.get("accounting_basis"))}. '
                         f'Devise : {esc(calculated.get("currency"))}. Fin de période : {esc(calculated.get("period_end"))}.</p>'
                         f'<p class="fineprint">{esc(calculated.get("roe_method"))}. '
                         f'BPA : {esc(calculated.get("eps_denominator"))}. '
                         f'P/B : {esc(calculated.get("book_denominator"))}.</p>'
                         f'<p class="fineprint">{esc(calculated.get("net_debt_method"))}</p>')
    from .accounting import details_html as accounting_details
    financial_details += accounting_details(item.get('accounting_profile'))
    if calculated.get('roe_average_equity_pct') is not None:
        financial_details += (f'<p><strong>ROE sur fonds propres moyens : {number(calculated["roe_average_equity_pct"])} %.</strong> '
            'Résultat annuel rapporté à la moyenne des fonds propres de début et fin d’exercice contrôlés. '
            'Mesure complémentaire ; le score et la comparaison conservent le ROE de clôture.</p>')
    debt_check = calculated.get('debt_reconciliation') or {}
    if debt_check.get('status') == 'unresolved':
        financial_details += (f'<div class="banner"><strong>Dette nette à rapprocher — ratios suspendus</strong><p>'
            f'Calcul issu du bilan : {number(debt_check.get("calculated_mmad"))} MMAD ; '
            f'chiffre publié par la société : {number(debt_check.get("reported_mmad"))} MMAD. '
            f'Écart : {number(debt_check.get("difference_mmad"))} MMAD. '
            'Ces valeurs servent au contrôle et ne sont pas deux ratios validés. Un écart peut venir de périmètres différents.</p></div>')
    if debt_check.get('status') == 'scope_reconciled':
        bridge = debt_check['bridge']
        financial_details += (f'<div class="banner"><strong>Dette : périmètres rapprochés</strong><p>'
            f'Dette financière nette calculée : {number(debt_check["calculated_mmad"])} MMAD ; '
            f'indicateur élargi publié : {number(debt_check["reported_mmad"])} MMAD. '
            f'{esc(bridge.get("definition"))}</p><p>Composantes du pont : '
            + ' ; '.join(f'{esc(p.get("label") or p["key"])} : {number(p["value_mmad"])} MMAD' for p in bridge['components'])
            + f'. Total reconstitué : {number(bridge["reconstructed_reported_mmad"])} MMAD ; '
            f'résidu : {number(bridge["residual_mmad"])} MMAD (arrondis du document, tolérance absolue 1 MMAD).</p></div>')
    debt_review = debt_check.get('primary_review') or {}
    if debt_review:
        financial_details += (f'<details><summary>Preuves du contrôle de dette</summary><p>{esc(debt_review.get("conclusion"))}</p>'
            f'<p class="fineprint">Revue du {esc(debt_review.get("reviewed_at"))} · pages PDF {esc(debt_review.get("pages"))}. '
            'Contrôle annuel ; ne remplace pas les comptes semestriels.</p></details>')
    for ref in calculated.get('external_references', []):
        if str(ref.get('url', '')).startswith('https://'):
            financial_details += (f'<details><summary>Comparer avec une source extérieure</summary><p>{esc(ref.get("note"))}</p>'
                f'<a href="{esc(ref["url"])}" target="_blank" rel="noopener noreferrer">{esc(ref.get("name"))}</a></details>')
    if calculated.get('warnings'):
        financial_details += '<details><summary>Réserves sur les fondamentaux</summary><ul>'+''.join(
            f'<li>{esc(w)}</li>' for w in calculated['warnings'])+'</ul></details>'
    audit = calculated.get('financial_audit') or {}
    if audit:
        freshness = audit.get('freshness') or {}
        label = ('Restrictions de calcul' if audit.get('blocked_metrics') else
                 'Traçabilité à compléter' if audit.get('status') == 'review_required' else
                 'Contrats de calcul contrôlés')
        newer = (f'<p>Publication plus récente : {esc(freshness.get("latest_report_period_end"))}. '
                 'Les ratios annuels conservent leur période ; aucun semestre n’est annualisé.</p>'
                 if freshness.get('newer_report_available') else '')
        financial_details += (f'<details><summary>Contrôles des calculs · {label}</summary>'
            f'{newer}<p>Unités, dates, périmètres et dénominateurs contrôlés automatiquement. '
            'Les incompatibilités explicites suspendent les ratios concernés ; '
            'une référence documentaire ne certifie pas le rapport.</p>'
            '<a href="../financial-health.json">Consulter le relevé des contrôles</a></details>')
    review = calculated.get('financial_review') or {}
    if review:
        financial_details += (f'<section class="panel"><h3>Rapprochement documentaire · {esc(review.get("reviewed_at"))}</h3>'
            f'<p>{esc(review.get("conclusion"))}</p><p class="fineprint">{esc(review.get("method"))}</p>'
            '<p class="fineprint">Contrôle de pages sélectionnées, pas certification du rapport complet.</p></section>')
    semester_details = ''
    recent = calculated.get('latest_report') or {}
    if str(recent.get('document_url','')).startswith('https://'):
        comparison = ''
        current_net, previous_net = recent.get('reported_net_millions'), recent.get('reported_net_previous_millions')
        if (recent.get('reported_net_label') and recent.get('reported_net_previous_period_end')
                and isinstance(current_net, (int, float)) and not isinstance(current_net, bool)
                and isinstance(previous_net, (int, float)) and not isinstance(previous_net, bool)
                and math.isfinite(current_net) and math.isfinite(previous_net) and previous_net > 0):
            comparison = (f'<p>Même semestre au {esc(recent["reported_net_previous_period_end"])} : '
                f'{number(previous_net)} millions de {esc(recent.get("currency"))} ; '
                f'variation du résultat part du groupe : {number((current_net / previous_net - 1) * 100)} %.</p>')
        semester_details = (f'<section class="panel" id="publication-semestrielle"><h3>Publication semestrielle · {esc(recent.get("period_end"))}</h3>'
            f'<p>{esc(calculated.get("semester_activity_label", "CA"))} : {number(recent.get("revenue_millions"))} millions de {esc(recent.get("currency"))} ; '
            f'{esc(recent.get("reported_net_label", "résultat selon le périmètre du document"))} : {number(recent.get("reported_net_millions"))} millions.</p>'
            f'{semester_chart(recent)}{comparison}'
            f'<details class="reading-details"><summary>Source et périmètre du semestre</summary><p class="fineprint">{esc(recent.get("accounting_basis"))}. Référence : {esc(recent.get("pages"))}. '
            f'{esc(recent.get("note") or "")}</p>'
            f'<a href="{esc(recent["document_url"])}" target="_blank" rel="noopener noreferrer">Document semestriel référencé</a>'
            '<p class="fineprint">Relevé importé, non recertifié. Présenté séparément des ratios annuels : aucun doublement du semestre, aucun mélange des périmètres.</p></details></section>')
    statistics = item.get('historical_statistics') or {}
    statistic_rows = ''.join(
        f'<tr><td>{h["horizon_sessions"]} séances</td><td>{h["observations"]}</td>'
        f'<td>{number(h.get("positive_frequency_pct"))} %</td><td>{number(h.get("median_return_pct"))} %</td>'
        f'<td>{number(h.get("p10_return_pct"))} / {number(h.get("p90_return_pct"))} %</td>'
        f'<td>{" / ".join(number(x) for x in h["wilson95_pct"])+" %" if h.get("wilson95_pct") else "Échantillon insuffisant (< 30)"}</td></tr>'
        for h in statistics.get('horizons',[]))
    statistics_html = ('<section class="panel"><span class="eyebrow">Statistiques, pas prédiction</span><h2>Distribution des rendements historiques</h2>'
        f'<p class="panel-sub">{esc(statistics.get("first_session"))} → {esc(statistics.get("last_session"))}. '
        'Fenêtres non chevauchantes ; la fréquence positive n’est pas une probabilité de hausse demain.</p>'
        '<div class="tablewrap"><table><thead><tr><th>Horizon</th><th>Observations</th><th>Fréquence positive</th><th>Rendement médian</th><th>Percentiles 10 / 90</th><th>Intervalle Wilson 95 %</th></tr></thead>'
        f'<tbody>{statistic_rows}</tbody></table></div><p class="fineprint">{esc(statistics.get("note"))}</p></section>')
    contributors = score.get('contributors') or {}
    score_factors = ''.join(
        f'<div class="score-factor"><div class="score-factor-heading"><span>{esc(key)}</span><strong>{number(value["points"],0)} / {number(value["weight"],0)}</strong></div>'
        f'<div class="factor-track"><span class="factor-fill {"factor-high" if value["points"] / value["weight"] >= .7 else "factor-mid" if value["points"] / value["weight"] >= .35 else "factor-low"}" style="width:{max(0,min(100,100*value["points"]/value["weight"])):.0f}%"></span></div></div>'
        for key,value in contributors.items() if value.get('weight',0)>0)
    evidence=calculated.get('evidence') or {}
    doc=calculated.get('document_url')
    evidence_html=(f'<a href="{esc(doc)}" rel="noopener noreferrer" target="_blank">Rapport référencé · exercice {esc(calculated.get("exercise"))}</a> · '
                   + esc(', '.join(f'{k} p.{v["page"]}' for k,v in evidence.items()) or 'Aucun chiffre exploitable')
                   if doc else 'Aucun rapport sourcé disponible dans cette archive.')
    if evidence:
        financial_details += ('<details><summary>Chiffres d’entrée et pages sources</summary><ul>' + ''.join(
            f'<li>{esc(k)} : {number(v["value"],6)} {esc(v["unit"])} · '
            f'<a href="{esc(v.get("document_url") or doc)}#page={v["page"]}" rel="noopener noreferrer" target="_blank">page PDF {v["page"]}</a>'
            f' · {esc(v.get("validation_status"))}<br>{esc(v.get("note"))}</li>'
            for k,v in evidence.items())+'</ul></details>')
    body = (header('../index.html', fixture["snapshot_updated"])
            + '<main class="issuer-page">' + issuer_heading(item, record, collection)
            + issuer_snapshot(item)
            + listing_html
            + f'<section class="panel chart-workspace" id="graphique" data-chart-symbol="{esc(symbol)}"><div class="section-heading"><div><span class="eyebrow">Historique graphique · {esc(symbol)}</span><h2>Prix & volumes</h2></div><span class="chart-frequency">1 jour · MAD · cours non ajustés</span></div><p class="panel-sub">Historique {esc(first)} → {esc(last)} · {len(bars)} séances. Pointez une séance ou choisissez un outil de tracé.</p>{graph(bars, indicator_since=bars[-record["sessions_since_resume"]]["d"] if record.get("resumed_recently") and isinstance(record.get("sessions_since_resume"),int) and 0 < record["sessions_since_resume"] <= len(bars) else None)}</section>'
            + f'<details class="reading-details"><summary>Liquidité et profondeur de l’historique</summary><div class="detail-grid">{cards}</div>{caveat}</details>'
            + f'<section class="panel" id="fondamentaux"><span class="eyebrow">Comptes annuels · {esc(calculated.get("exercise") or "non documentés")}</span><h2>Résultats & ratios</h2>{financial_dashboard(item)}{financial_history(item)}{semester_details}'
            + f'<details class="reading-details" id="verifications"><summary>Sources, méthodes et réserves financières</summary><p class="fineprint">{evidence_html}</p>{financial_details}<p class="fineprint">Vert et rouge indiquent le signe du ROE et de la croissance ; PER et P/B restent neutres.</p></details></section>'
            + sector_card(item)
            + f'<section class="panel" id="technique"><span class="eyebrow">Indicateurs calculés</span><h2>Tendance, momentum et risque</h2><div class="detail-grid">{tech_cards}{tech_extended}</div><p class="fineprint">Niveaux sur 20 séances précédentes, sans la séance du jour. Après reprise, seules les séances postérieures sont comparées.</p></section>'
            + f'<section class="panel"><span class="eyebrow">Score canonique · {esc(score.get("version"))}</span><h2>{number(score.get("value"),0) if score.get("value") is not None else "Non calculable"} / 100 · {esc(score.get("state"))}</h2><p>Couverture des facteurs : {number(score.get("coverage_pct"),0)} %. Score descriptif, sans prévision de cours.</p><details class="reading-details"><summary>Composition du score</summary><div class="score-factors">{score_factors or "Aucun facteur admissible"}</div><p class="fineprint">Couleurs : proportion de points obtenus dans chaque facteur, sans prévision de rendement.</p></details></section>'
            + '<div id="risques">' + statistics_html
            + research_panels(item)
            + '</div>'
            + f'<section class="panel" id="historique"><div class="section-heading"><div><span class="eyebrow">Historique à la demande</span><h2>{len(bars)} séances disponibles</h2><p class="panel-sub">Les données détaillées sont accessibles dans le fichier CSV.</p></div><a class="btnlink" href="../historique/{esc(symbol)}.csv" download>CSV · {esc(symbol)}</a></div><p class="fineprint">Les volumes sont exprimés en nombre de titres. Les anomalies OHLC sont signalées dans le CSV.</p></section>'
            + quality_card(item) + documentary_status(item)
            + '<details class="panel reading-details"><summary>Provenance de l’archive</summary><p class="fineprint">Archive initiale copiée en lecture seule du moteur précédent. ' + f'Commit source initial des données historiques {esc(fixture["source_commit"])} ; snapshot {esc(fixture["snapshot_updated"])}. Ancien moteur : {esc(item["legacy_comparison"]["sig"])} / {esc(item["legacy_comparison"]["sigBvc"])}. Ces champs ne pilotent aucun calcul Nour.</p></details></main>'
            + '<footer>BVC Analyzer Nour · données et documents datés ; valider les sources avant toute décision financière.</footer>')
    return shell(f'{symbol} · {record["name"]}', body, style, script)


def home_page(fixture, report, style, script):
    items = {r["symbol"]: r for r in report["results"]}
    coverage = report.get('fundamental_coverage') or {}
    fundamental_summary = ('<details class="panel"><summary>Couverture des fondamentaux et limites</summary>'
        f'<p>{coverage.get("referenced",0)} / {len(items)} rapports annuels référencés ; '
        f'{coverage.get("with_recent_report",0)} publications semestrielles. '
        f'BPA calculable : {coverage.get("with_eps",0)} ; P/B : {coverage.get("with_pb",0)} ; ROE : {coverage.get("with_roe",0)}.</p>'
        f'<p class="fineprint">Sans rapport annuel dans cette archive : {esc(", ".join(coverage.get("missing_documents",[])))}. '
        f'Univers courant : {coverage.get("current_universe",len(items))} ; dossiers suspendus conservés : {esc(", ".join(coverage.get("archived_symbols",[])) or "aucun")}. '
        f'Publications courantes absentes : {esc(", ".join(coverage.get("current_missing_documents",[])) or "aucune")}, avec explication sur les fiches. '
        'Une référence n’est pas une certification. Le semestre reste séparé des ratios annuels. '
        'Le score décrit des facteurs observés, pas une probabilité de gain.</p></details>')
    rows = []
    for symbol in fixture["symbols"]:
        r, record = items[symbol], fixture["records"][symbol]
        search = f'{symbol} {record["name"]} {record.get("sector", "")}'.lower()
        search = ''.join(c for c in __import__('unicodedata').normalize('NFD', search) if __import__('unicodedata').category(c) != 'Mn')
        score=r.get('canonical_score',{})
        score_text = number(score.get('value'), 0) if score.get('value') is not None else '—'
        view = quote_view(r, record)
        bars = record['candles']
        close_reference = (f'{number(view["reference_price"])} MAD<br><small>{date_label(view["reference_session"])}</small>'
                           if view['reference_session'] else '<span class="muted">Indisponible</span>')
        change = view['change_pct']
        change_reference = (f'<small class="quote-kind" data-change-reference>Depuis le {date_label(view["reference_session"])}</small>'
                            if change is not None else '')
        tone = 'gain' if change is not None and change>0 else 'loss' if change is not None and change<0 else 'muted'
        history_link = (f'<a class="csv-button" href="historique/{esc(symbol)}.csv" download aria-label="Historique CSV de {esc(symbol)}">CSV</a>'
                        if bars else '<span class="muted">Cotation suspendue</span>' if r.get('decision') == 'SUSPENDU' else '<span class="muted">Indisponible</span>')
        rows.append(f'<tr data-market-row data-quote-symbol="{esc(symbol)}" data-quote-mode="{"provisional" if view["provisional"] else "close"}" data-search="{esc(search)}" data-sector="{esc(record.get("sector") or "Autre")}" data-score="{esc(score.get("value") if score.get("value") is not None else -1)}"><td><a class="company-cell" href="titres/{esc(symbol)}.html">{company_logo(symbol)}<span>{esc(symbol)}</span></a></td><td>{esc(record["name"])}</td><td><strong data-primary-price>{number(view["price"])} MAD</strong><small class="quote-kind">{view["label"]}</small></td><td class="{tone}">{number(change)} %{change_reference}</td><td>{quote_clocks(view)}</td><td>{close_reference}</td><td>{score_text}</td><td><span class="status {esc(r["decision"])}">{esc("Cours disponible · volume à vérifier" if r.get("price_observation") else r["decision"])}</span><small class="muted"> {esc((r.get("history_readiness") or {}).get("label"))}</small></td><td>{history_link}</td></tr>')
    sectors=sorted(set((fixture['records'][s].get('sector') or 'Autre') for s in fixture['symbols']))
    sector_options=''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in sectors)
    body = (header('index.html', (report.get('market_overview') or {}).get('asof') or fixture["snapshot_updated"])
            + '<main><div class="hero market-hero"><span class="eyebrow">Bourse de Casablanca</span><h1>Marché <em>& séance.</em></h1><p>Le MASI et le bilan du marché, puis les valeurs à explorer.</p>'
            + '<div class="primary-actions"><a class="btnlink" href="cloture.html">Dernier briefing de clôture</a><a class="btnlink outline" href="briefing.html">Point de marché</a><a class="btnlink outline" href="actualites.html">Actualités</a></div></div>'
            + market_panel(report)
            + research_teaser(report)
            + '<section class="panel"><div class="section-heading"><div><span class="eyebrow">Contexte indépendant des scores</span><h2>Macro et international</h2><p>12 instruments : indices, devises, risque et matières premières. Cotations datées, alertes Maroc / international et état des sources.</p></div><a class="btnlink outline" href="macro.html">Ouvrir les marchés mondiaux</a></div></section>'
            + fundamental_summary
            + fundamental_explorer(report)
            + '<section class="panel"><div class="section-heading"><div><span class="eyebrow">Univers complet</span><h2>Choisir une valeur</h2></div><div class="filters"><input id="search" class="search" type="search" aria-label="Rechercher une valeur" placeholder="Rechercher un code ou une société"><select id="sector" aria-label="Filtrer par secteur"><option value="">Tous les secteurs</option>'+sector_options+'</select><button type="button" id="sort-score">Trier par score</button></div></div>'
            + f'<p class="panel-sub">{len(items)} valeurs suivies · le dernier cours collecté en séance apparaît en premier, avec le libellé provisoire. La variation le compare à la dernière clôture ; hors séance, elle compare les deux dernières clôtures. Cotation et collecte ont leurs dates propres. Scores, ratios et graphiques restent calculés sur les clôtures.</p><div class="tablewrap"><table><thead><tr><th>Code</th><th>Société</th><th>Dernier cours disponible</th><th>Variation</th><th>Cotation & collecte</th><th>Clôture de référence</th><th>Score</th><th>État des données</th><th>Historique</th></tr></thead><tbody id="market-body">{"".join(rows)}</tbody></table></div>'
            + '<p class="fineprint">Les états décrivent la disponibilité des données, jamais une recommandation. Un historique peut rester indisponible tant qu’aucune séance validée n’a été importée.</p></section>'
            + '<details class="panel"><summary>Suivi des mises à jour</summary>' + runtime_panel(report.get('runtime'), report.get('intraday')) + '</details></main>'
            + '<footer>BVC Analyzer Nour · moteur indépendant · aucune écriture vers le moteur principal.</footer>')
    return shell('Marché et historiques', body, style, script)


def news_page(fixture, report, style, script):
    health=report.get('news_health') or {}
    health_line=(f'<p class="source-age">Dernière tentative de collecte : {esc(health.get("checked_at"))} · '
                 f'état {esc(health.get("status","non renseigné"))}. Sans succès récent, les liens conservés ne sont pas présentés comme une nouvelle collecte.</p>')
    # Preserve every archived alert for search, but present official documents
    # and market-relevant items first. A secondary headline is not proof.
    articles = sorted(report.get('news', []),
                      key=lambda a: (a.get('tier') == 'S1', market_relevant(a),
                                     a.get('published_at') or ''), reverse=True)
    body = (header('index.html', fixture['snapshot_updated'])
            + '<main><div class="hero"><span class="eyebrow">Radar documentaire</span><h1>Publications et alertes à vérifier</h1><p>Documents officiels d’abord, puis alertes de marché, puis autres éléments de veille. Le rattachement au titre et la source sont visibles ; aucun article ne contribue au score.</p></div>'
            + health_line
            + radar_html(articles) + feed_health_html(health)
            + '</main><footer>BVC Analyzer Nour · actualités réservées à la veille · NLP 0 %.</footer>')
    return shell('Actualités', body, style, script)


def macro_page(fixture, report, style, script):
    context = report.get('macro') or {}
    articles = [a for a in report.get('news',[]) if a.get('feed_id')]
    articles.sort(key=lambda a:a.get('published_at',''),reverse=True)
    body=(header('index.html',fixture['snapshot_updated'])
        + '<main><div class="hero"><span class="eyebrow">Contexte de marché · aucune pondération décisionnelle</span><h1>Macro &amp; international</h1><p>Les mêmes 12 instruments que le moteur principal, collectés indépendamment par Nour. Sources et dates visibles ; actualités filtrables, sans analyse de sentiment ni prévision.</p></div>'
        + '<section class="panel">'+markets_html(context)+'</section>'
        + '<div class="section-heading"><h2>Radar macro et international</h2><a class="btnlink outline" href="actualites.html">Tous les documents et alertes</a></div>'
        + radar_html(articles) + feed_health_html(report.get('news_health') or {})
        + '</main><footer>BVC Analyzer Nour · contexte daté, sans influence sur les scores.</footer>')
    return shell('Macro et international',body,style,script)


def briefing_page(fixture, briefing, style, script):
    if briefing.get('editorial_version'):
        from .briefing_view import render_editorial
        cov=briefing['coverage']
        notice=f'<div class="banner">{esc(briefing["edition_notice"])}</div>' if briefing.get('edition_notice') else ''
        links=''.join(f'<a class="btnlink outline" href="{esc(x["url"])}">{esc(x["label"])} · {esc(x["date"])}</a>' for x in briefing.get('edition_links',[]))
        txt=briefing.get('text_url')
        if txt: links+=f'<a class="btnlink outline" href="{esc(txt)}" download>Version texte avec sources</a>'
        toc=''.join(f'<a href="#{anchor}">{label}</a>' for anchor,label in [('essentiel','L’essentiel'),('secteurs','Secteurs'),('flux','Liquidité'),('valeurs','Valeurs'),('fondamentaux','Fondamentaux'),('macro','Macro'),('scenarios','Scénarios'),('vigilance','Vigilance')])
        body=(header('index.html',briefing['snapshot_updated'])
              +f'<main class="editorial-briefing"><div class="hero"><span class="eyebrow">Analyse de marché · {esc(briefing["editorial_version"])}</span><h1>{esc(briefing.get("title","Point de séance"))}</h1><p>Séance {esc(briefing["market_session"])} · préparé le {esc(briefing["generated_for"])}.</p><div class="stamp">{cov["quoted_session"]}/{cov["titles"]} valeurs à cette date · {cov["observable"]} observables</div><div class="primary-actions">{links}</div></div>{notice}'
              +f'<nav class="brief-toc" aria-label="Rubriques du briefing">{toc}</nav>'
              +render_editorial(briefing,lambda item: intraday_line(item.get('intraday_quote'),briefing.get('intraday',{}).get('observed_at')))
              +runtime_panel(briefing.get('runtime'),briefing.get('intraday'))
              +f'<div class="banner">{esc(briefing["limitations"])} Les actualités ne contribuent jamais aux scores.</div></main><footer>BVC Analyzer Nour · faits datés, lectures conditionnelles et sources consultables.</footer>')
        return shell('Briefing',body,style,script)
    focus = []
    for item in briefing['focus']:
        focus.append(f'<article class="brief-item"><div class="focus-header"><h3><a href="titres/{esc(item["symbol"])}.html">{esc(item["symbol"])} · {esc(item["name"])}</a></h3><strong>{number(item["price"])} MAD</strong></div><p>Clôture {esc(item["asof"])} · Score {number(item["score"],0) if item["score"] is not None else "non calculable"} · données {esc(item["data_status"])}</p><p>Support {number(item["support"])} · résistance {number(item["resistance"])} MAD · RSI {number(item["rsi"])} · activité {number(item["activity"])} ×</p><p>{esc(item["scenario"])}.</p></article>')
        focus[-1] = focus[-1].replace('</article>', intraday_line(item.get('intraday_quote'), briefing.get('intraday',{}).get('observed_at')) + '</article>')
    headlines = ''.join(f'<li><a href="{esc(a["url"])}" target="_blank" rel="noopener noreferrer">{esc(a["title"])} ↗</a> <span class="muted">{esc(a["publisher"])} · {esc(a["published_at"][:10])}</span></li>' for a in briefing.get('news', []))
    index = briefing.get('index') or {}
    index_line = (f'MASI {number(index.get("value"))} · variation {number(index.get("change_pct"))} %.' if index else esc(briefing.get('index_notice')))
    cov=briefing['coverage']
    links = ''.join(f'<a class="btnlink outline" href="{esc(link["url"])}">{esc(link["label"])} · {esc(link["date"])}</a>' for link in briefing.get('edition_links',[]))
    notice = f'<div class="banner">{esc(briefing["edition_notice"])}</div>' if briefing.get('edition_notice') else ''
    body = (header('index.html', briefing['snapshot_updated'])
            + f'<main><div class="hero"><span class="eyebrow">Briefing de marché</span><h1>{esc(briefing.get("title", "Point de séance"))}</h1><p>Préparé le {esc(briefing["generated_for"])} à partir des données datées disponibles.</p><div class="stamp">Dernière séance clôturée repérée : {esc(briefing["market_session"])} · {cov["quoted_session"]}/{cov["titles"]} valeurs cotées à cette date · {cov["observable"]} observables</div><div class="primary-actions">{links}</div></div>{notice}'
            + runtime_panel(briefing.get('runtime'), briefing.get('intraday'))
            + f'<section class="panel"><h2>État du marché</h2><p>{index_line}</p><p>{esc(briefing.get("market_summary") or "")}</p><p>Statut de la source : {esc(briefing.get("market_status"))}. Le calcul conserve les dates par valeur ; il ne prolonge pas un cours absent sur une séance récente.</p></section>'
            + '<section class="panel"><h2>Valeurs à examiner</h2><p class="panel-sub">Niveaux techniques descriptifs établis sur les séances disponibles ; ils ne prédisent aucune trajectoire.</p><div class="brief-grid">'+''.join(focus)+'</div></section>'
            + '<section class="panel"><h2>Publications récentes</h2><ul class="headlines">'+(headlines or '<li>Aucune publication récente dans le flux indexé.</li>')+'</ul><a class="btnlink" href="actualites.html">Ouvrir tout le radar</a></section>'
            + f'<div class="banner">{esc(briefing["limitations"])} Les actualités ne contribuent jamais aux scores. Vérifier les documents d’origine avant décision.</div></main><footer>BVC Analyzer Nour · briefing reproductible depuis le snapshot publié.</footer>')
    return shell('Briefing', body, style, script)


def sector_page(report, style, script):
    """Human-readable, explicitly uncertified per-issuer source review."""
    from .sector_audit import audit_sector_report
    audit = audit_sector_report(report)
    status_labels = {
        'archived_suspension': 'Cotation suspendue · dossier historique',
        'known_reporting_gap': 'Publications anciennes · retard documenté',
        'missing_primary_document': 'Document primaire absent',
        'financial_audit_blocked': 'Ratios bloqués : rapprochement nécessaire',
        'primary_page_check_required': 'Contrôle primaire à réaliser',
        'additional_review_required': 'Contrôle complémentaire',
        'selected_pages_checked': 'Pages sélectionnées contrôlées',
    }
    rows = []
    for item in sorted(audit['issuers'], key=lambda r: (str(r['family']), r['symbol'])):
        symbol = item['symbol']
        source = item.get('document_url')
        link = (f'<a href="{esc(source)}" target="_blank" rel="noopener noreferrer">Document ↗</a>'
                if isinstance(source, str) and source.startswith('https://') else 'Document non référencé')
        business = ', '.join(item['business_kpis_to_collect']) or 'Méthode métier à compléter'
        missing = ', '.join(item['missing_annual_fact_groups'])
        unverified = ', '.join(item['unverified_annual_fact_groups'])
        rows.append(
            f'<tr><td><a href="titres/{esc(symbol)}.html">{esc(symbol)}</a></td>'
            f'<td>{esc(item["family"])}</td>'
            f'<td>{esc(status_labels.get(item["status"], item["status"]))}</td>'
            f'<td>{item["selected_page_evidence_count"]}/{item["evidence_count"]} faits documentés</td>'
            f'<td>{esc(business)}'
            + (f'<p class="muted">Faits annuels à retrouver : {esc(missing)}</p>' if missing else '')
            + (f'<p class="muted">Faits présents mais à contrôler dans le PDF : {esc(unverified)}</p>' if unverified else '')
            + f'</td><td>{link}</td></tr>')
    priority_rows = []
    for action in audit['review_queue']:
        detail = action.get('debt_comparison_mmad')
        debt = (f'<p class="muted">Calcul : {number(detail.get("calculated_mmad"),3)} MDH ; '
                f'publication : {number(detail.get("reported_mmad"),3)} MDH ; '
                f'écart : {number(detail.get("difference_mmad"),3)} MDH.</p>'
                if detail else '')
        source = action.get("document_url")
        source_link = (f'<a href="{esc(source)}" target="_blank" rel="noopener noreferrer">Rapport annuel ↗</a>'
                       if isinstance(source, str) and source.startswith("https://") else "Source primaire à retrouver")
        pages = ', '.join(f'{row["field"]} : p. {row["page_hint"]}'
                          for row in action.get("source_pages_to_check", []))
        page_hint = f'<p class="muted">Pages indicatives à vérifier : {esc(pages)}</p>' if pages else ''
        priority_rows.append(
            f'<tr><td>{esc(action["priority"])}</td>'
            f'<td><a href="titres/{esc(action["symbol"])}.html">{esc(action["symbol"])}</a></td>'
            f'<td>{esc(action["code"])}</td>'
            f'<td>{esc(action["instruction"])}{debt}{page_hint}</td>'
            f'<td>{esc(action.get("annual_exercise"))} · {source_link}</td></tr>')
    priority_table = ('<section class="panel"><h2>Blocages à rapprocher</h2>'
                      + f'<p>{audit["blocking_issuers"]} sociétés avec ratios suspendus ; '
                      + f'{audit["blocking_actions"]} actions documentaires prioritaires. '
                      + 'Aucun ratio ne sera débloqué par cette file de contrôle.</p>'
                      + '<div style="overflow-x:auto"><table><thead><tr>'
                      + '<th>Priorité</th><th>Société</th><th>Contrôle</th><th>Travail requis</th><th>Rapport</th>'
                      + '</tr></thead><tbody>' + ''.join(priority_rows)
                      + '</tbody></table></div></section>')
    body = (
        header('index.html', report.get('snapshot_updated') or '')
        + '<main><div class="hero"><span class="eyebrow">Contrôle indépendant · Nour</span>'
        + '<h1>Analyse par métier et fiabilité documentaire</h1>'
        + '<p>Chaque société est examinée selon son activité, sans comparer mécaniquement banques, BTP, tourisme ou santé. '
        + 'Les indicateurs cités sont des points à vérifier, pas des résultats observés.</p>'
        + '<p><a class="btnlink" href="comptabilite.html">Méthodes comptables par société et métier</a></p>'
        + f'<div class="stamp">{audit["universe"]} sociétés · {audit["curated"]} avec grille métier spécifique · '
        + f'{audit["selected_pages_reviewed_issuers"]} avec au moins un fait appuyé par une page contrôlée</div></div>'
        + priority_table
        + '<section class="panel"><h2>Inventaire des contrôles</h2>'
        + '<p>Une page sélectionnée contrôlée ne certifie pas un rapport entier. '
        + 'Une source seulement référencée doit encore être rapprochée de son PDF. '
        + 'Les indicateurs manquants restent indisponibles.</p>'
        + '<div style="overflow-x:auto"><table><thead><tr>'
        + '<th>Société</th><th>Métier</th><th>État</th><th>Preuves</th>'
        + '<th>Indicateurs à rechercher</th><th>Source</th>'
        + '</tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div>'
        + '<p><a class="btnlink outline" href="sector-readiness.json">Données d’audit JSON</a></p></section>'
        + '</main><footer>BVC Analyzer Nour · contrôle des sources, non certification comptable.</footer>')
    return shell('Métiers et fiabilité', body, style, script)


def write_diagnostics(report,output,style=None,script=None):
    output=Path(output)
    assets=Path(__file__).resolve().parents[1]/'web'
    if style is None:style=(assets/'nour.css').read_text()
    if script is None:script='\n'.join((assets/name).read_text() for name in ('nour.js','chart-controls.js','chart.js','market.js','bi.js'))
    from .diagnostics import dashboard
    from .sector_view import coverage_report
    journal = report.get('anomaly_journal') or {'entries':{}}
    (output/'anomalies.html').write_text(shell('Surveillance des anomalies',
        header('index.html',report['snapshot_updated'])+dashboard(journal,report),style,script),encoding='utf-8')
    (output/'anomalies.json').write_text(json.dumps(journal,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
    (output/'couverture.json').write_text(json.dumps(coverage_report(report),ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')


def build_site(fixture, report, output, briefing=None, editions=None, closing=None):
    validate_catalog(fixture['symbols'])
    # Secondary comparisons explain differences; they never feed calculations.
    from .screener_view import body as screener_body, summary_card, visible_state
    import hashlib
    root = Path(__file__).resolve().parents[1]
    try:
        comparison_path = root / 'data/screener_reconciliation.json'
        comparison = json.loads(comparison_path.read_text()) if comparison_path.exists() else {}
        original_facts = json.loads((root / 'data/facts_reference.json').read_text())['records']
        facts_hash = 'sha256:' + hashlib.sha256(json.dumps(original_facts, sort_keys=True,
            separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()).hexdigest()
        comparison = visible_state(comparison, report['analysis_date'], facts_hash)
    except (OSError, ValueError, KeyError, TypeError):
        comparison = visible_state({'status': 'unavailable',
            'collection_error_code': 'local_comparison_unreadable'}, report['analysis_date'])
    report['external_financial_comparison'] = {k: comparison.get(k) for k in
        ('status', 'checked_at', 'last_success_at', 'source_generated_at',
         'source_sha256', 'nour_facts_sha256', 'summary', 'automatic_corrections', 'documents_certified')}
    fixture = {**fixture, 'records': {s: {**rec, 'candles': [b for b in (rec.get('candles') if isinstance(rec.get('candles'),list) else [])
        if isinstance(b,dict) and isinstance(b.get('d'), str) and b['d'] <= report['analysis_date']
        and b['d'] != (rec.get('quarantined_market') or {}).get('session')]}
        for s in fixture['symbols'] for rec in [fixture['records'].get(s) or {'symbol':s,'candles':[]}]}}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output / "titres").mkdir(exist_ok=True)
    (output / "historique").mkdir(exist_ok=True)
    assets = Path(__file__).resolve().parents[1] / "web"
    for asset in ('assistant.js', 'assistant-domains.js', 'assistant-query.js', 'research.js', 'diagnostics.js', 'assistant.css', 'bi.css', 'assistant-config.json'):
        source=assets.parent/'backend/query.cjs' if asset=='assistant-query.js' else assets/asset
        if (output / asset).resolve() != source.resolve():
            (output / asset).write_bytes(source.read_bytes())
    if (assets/'logos').exists():
        import shutil
        if (output/'logos').resolve() != (assets/'logos').resolve():
            shutil.copytree(assets/'logos', output/'logos', dirs_exist_ok=True)
    logo_manifest = assets.parent/'data/company_logos.json'
    if logo_manifest.exists():
        (output/'company-logos.json').write_bytes(logo_manifest.read_bytes())
    style = (assets / "nour.css").read_text(encoding="utf-8")
    script = '\n'.join((assets / name).read_text(encoding='utf-8') for name in ('nour.js', 'chart-controls.js', 'chart.js', 'market.js', 'bi.js'))
    (output/'screener-reconciliation.json').write_text(json.dumps(comparison,
        ensure_ascii=False, allow_nan=False, indent=2)+'\n', encoding='utf-8')
    from .screener_primary_view import review_note
    primary_review_path = root/'docs/screener-primary-review-2026-11-09.json'
    primary_review = json.loads(primary_review_path.read_text()) if primary_review_path.exists() else {}
    # A dated review is never backfilled into an earlier analysis.
    primary_note = review_note(primary_review, report['analysis_date'])
    (output/'screener-primary-review.json').write_text(json.dumps(primary_review if primary_note else {},
        ensure_ascii=False, allow_nan=False, indent=2)+'\n', encoding='utf-8')
    (output/'contre-verification.html').write_text(shell('Contre-vérification financière',
        header('index.html', report.get('snapshot_updated') or '') +
        screener_body(comparison, report['analysis_date']).replace('</main>', primary_note+'</main>'),
        style, script), encoding='utf-8')
    from .resilience import guarded
    pages={}
    for row in report['results']:
        symbol=row['symbol'];rec=fixture['records'][symbol]
        pages[symbol]=guarded(row,'presentation',
            lambda row=row,rec=rec:detail_page(row,rec,fixture,style,script,report.get('health')),
            lambda symbol=symbol:shell(symbol,header('../index.html',report['snapshot_updated'])+
                '<main><section class="panel"><h1>'+esc(symbol)+'</h1><p>Fiche indisponible : erreur locale de présentation. '
                'Les données validées restent accessibles dans le rapport JSON.</p><a href="../report.json">Rapport</a> · '
                '<a href="../anomalies.html">Anomalies</a></section></main>',style,script))
        row['page_render_status']='unavailable' if any(x['domain']=='presentation' for x in row.get('resilience',{}).get('anomalies',[])) else 'available'
    # Renderer faults are visible in the persistent journal and report as well.
    from .diagnostics import update_journal
    report['anomaly_journal']=update_journal(report.get('anomaly_journal'),report,
        report.get('runtime',{}).get('built_at') or report['analysis_date'])
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2)+'\n',encoding='utf-8')
    (output / "index.html").write_text(home_page(fixture, report, style, script), encoding="utf-8")
    export_fundamentals_csv(report, output / 'fondamentaux.csv')
    (output / "actualites.html").write_text(news_page(fixture, report, style, script), encoding="utf-8")
    (output / "macro.html").write_text(macro_page(fixture, report, style, script), encoding="utf-8")
    (output / "metiers.html").write_text(sector_page(report, style, script), encoding="utf-8")
    from .accounting_view import body as accounting_body
    from .accounting import coverage as accounting_coverage
    (output/'comptabilite.html').write_text(shell('Méthodes comptables', accounting_body(report), style, script), encoding='utf-8')
    (output/'accounting-coverage.json').write_text(json.dumps(accounting_coverage(report['results']),ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
    write_diagnostics(report,output,style,script)
    from .economic_sources import load_catalog, catalog_page, catalog_summary
    from .sector_sources import monitor_html, validate_state
    economic_catalog = load_catalog()
    watch_file = Path(__file__).resolve().parents[1] / "data/sector_source_candidates.json"
    watch_state = json.loads(watch_file.read_text(encoding="utf-8")) if watch_file.exists() else None
    if watch_state is not None:
        validate_state(watch_state)
    (output / "sources.html").write_text(
        shell("Sources économiques marocaines",
              header("index.html", report.get("snapshot_updated") or "")
              + catalog_page(economic_catalog).replace("</main>", summary_card(comparison, report['analysis_date']) + market_sources(report) + logo_credits() + monitor_html(watch_state) + "</main>")
              + "<footer>BVC Analyzer Nour · sources contextuelles non certifiantes.</footer>",
              style, script), encoding="utf-8")
    (output / "economic-sources-summary.json").write_text(
        json.dumps(catalog_summary(economic_catalog), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    from .sector_audit import audit_sector_report
    (output / "sector-readiness.json").write_text(json.dumps(audit_sector_report(report), ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    (output/'recherche.html').write_text(shell('Laboratoire statistique',
        header('index.html', fixture['snapshot_updated']) + research_body(fixture, report),
        style, script), encoding='utf-8')
    research = report.get('research', {'rows': [], 'audit': []})
    (output/'recherche.json').write_text(json.dumps(research, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    with (output/'recherche.csv').open('w', encoding='utf-8-sig', newline='') as out:
        keys = ['symbol','horizon','signal_date','entry_date','exit_date','entry','exit','gross_pct','masi_pct','regime','period']
        writer = csv.DictWriter(out, fieldnames=keys, delimiter=';')
        writer.writeheader()
        writer.writerows(research.get('rows', []))
    if briefing is not None:
        (output / "briefing.html").write_text(briefing_page(fixture, briefing, style, script), encoding="utf-8")
    if closing is not None:
        (output / 'cloture.html').write_text(briefing_page(fixture, closing, style, script), encoding='utf-8')
    from .runtime import EDITIONS
    for key, edition in (editions or {}).items():
        (output / f"briefing-{EDITIONS[key]}.html").write_text(briefing_page(fixture, edition, style, script), encoding="utf-8")
    by_symbol = {r["symbol"]: r for r in report["results"]}
    for symbol in fixture["symbols"]:
        if not re.fullmatch(r"[A-Z0-9]{2,5}", symbol):
            raise ValueError(f"Unsafe symbol: {symbol!r}")
        rec = fixture["records"][symbol]
        (output / "titres" / f"{symbol}.html").write_text(pages[symbol], encoding="utf-8")
        with (output / "historique" / f"{symbol}.csv").open("w", encoding="utf-8-sig", newline="") as out:
            writer = csv.writer(out, delimiter=";")
            writer.writerow(["Séance", "Ticker", "Ouverture", "Plus Haut", "Plus Bas", "Clôture", "Titres Échangés", "Contrôle OHLC"])
            for bar in rec["candles"]:
                writer.writerow([bar.get("d"), symbol, bar.get("o"), bar.get("h"), bar.get("l"), bar.get("c"), bar.get("v"), quality(bar)])
    export_assistant(report, output)
