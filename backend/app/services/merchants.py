"""Names nearly everybody in Germany pays sooner or later, and what for.

A short list of our own: it only has to spare the first evening of sorting. Whoever sorts a payee
differently is right, their choice always comes first (services/sorting.py). Written as
services/importing/payee.py leaves names (`words`): small letters, no legal form, no branch number.
"""

_LIST: dict[str, str] = {
    "groceries": "rewe, edeka, aldi, aldi süd, aldi sued, aldi nord, lidl, penny, netto marken, netto city, kaufland, "
    "norma, tegut, globus, hit handelsgruppe, nahkauf, denns, denn's, alnatura, bio company, picnic, flaschenpost, "
    "hello fresh, hellofresh, dorfladen",
    "household": "dm, dm-drogerie, rossmann, müller drogerie, mueller drogerie, ikea, obi, bauhaus, hornbach, "
    "toom, hagebau, hagebaumarkt, tedi, woolworth, action",
    "eating_out": "mcdonalds, mcdonald's, burger king, subway, starbucks, vapiano, nordsee, lieferando, "
    "takeaway.com, wolt, uber eats, backwerk, le crobag, bäckerei, baeckerei, restaurant, pizzeria, gasthaus, "
    "gasthof, café, cafe, eiscafe, eisdiele, ristorante, trattoria, osteria, imbiss",
    "car": "aral, shell, esso, jet tankstelle, total energies, totalenergies, omv, agip, star tankstelle, "
    "raiffeisen tankstelle, tankstelle, adac, atu, tüv, tuev, dekra, enbw mobility, ionity, "
    "easypark, parkhaus, apcoa, contipark, kfz steuer",
    "transit": "db vertrieb, deutsche bahn, bahn.com, flixbus, flixtrain, bvg, mvg, mvv, hvv, kvb, rmv, vrr, vgn, vvs, "
    "nextbike, tier mobility, lime, voi, stadtmobil, share now, miles mobility",
    "phone_internet": "telekom deutschland, vodafone, telefonica, telefónica, o2, 1&1, 1und1, 1und1 telecom, congstar, "
    "aldi talk, drillisch, winsim, freenet, m-net, netcologne, deutsche glasfaser, tibber connect",
    "energy": "e.on, eon energie, vattenfall, enbw, rwe, lichtblick, naturstrom, tibber, octopus energy, "
    "ews schönau, polarstern, yello, eprimo, stadtwerke, swm, mainova, ewe, energieversorgung",
    "media": "netflix, spotify, disney, amazon prime, prime video, dazn, sky deutschland, wow tv, "
    "rtl, joyn, youtube premium, audible, apple.com bill, google play, rundfunk ard zdf, rundfunkbeitrag, "
    "beitragsservice, zeit verlag, spiegel verlag, süddeutsche zeitung",
    "insurance": "allianz, huk, huk-coburg, huk24, ergo, axa, generali, r+v, devk, gothaer, signal iduna, debeka, "
    "cosmosdirekt, württembergische, provinzial, lvm, vhv, hanse merkur, hansemerkur, barmenia, "
    "alte leipziger, wgv, nürnberger versicherung, nürnberger lebensversicherung",
    "health": "apotheke, apotheken, shop apotheke, docmorris, fielmann, apollo optik, apollo-optik, zahnarzt, "
    "zahnarztpraxis, zahnärzte, praxis, arztpraxis, krankenhaus, klinikum, physiotherapie",
    "clothing": "h&m, c&a, zara, zalando, deichmann, vinted, kik textilien, takko, ernstings family, "
    "ernsting's family, about you, peek cloppenburg, tk maxx, jako-o",
    "children": "kita, kindergarten, kindertagesstätte, kinderkrippe, musikschule, smyths toys, babyone",
    "leisure": "decathlon, thalia, hugendubel, buchhandlung, buchladen, kino, cinemaxx, cinestar, uci kinowelt, "
    "fitx, mcfit, urban sports, urbansports, steam, nintendo, playstation, eventim, schwimmbad, hallenbad, bouldern, "
    "boulderhalle, alpenverein, sportverein, tierpark, zoo",
    "travel": "booking.com, airbnb, lufthansa, ryanair, eurowings, easyjet, condor, tui, "
    "deutsche jugendherberge, jugendherberge, hotel, camping, campingplatz, fewo-direkt",
    "gifts": "aktion deutschland hilft, unicef, ärzte ohne grenzen, deutsches rotes kreuz, sos-kinderdorf, "
    "sos kinderdorf, brot welt, blume, fleurop",
    "taxes": "finanzamt, bundeskasse, finanzkasse, stadtkasse, gemeindekasse, landeskasse",
    "cash": "bargeldauszahlung, geldautomat, bargeldabhebung",
}
# What payers themselves write as the purpose, whoever the money goes to: a landlord is on no list.
# Only words that leave no doubt; whole words, only for money that goes out.
_PURPOSES: dict[str, str] = {
    "housing": "miete, kaltmiete, warmmiete, mietzahlung, hausgeld, nebenkosten, grundsteuer",
    "energy": "strom, stromabschlag, gasabschlag, fernwärme, fernwaerme, heizkosten, wasser abwasser",
    "loan": "darlehen, darlehensrate, kreditrate, tilgung, autokredit, baufinanzierung, ratenkredit, annuität",
    "investing": "sparplan, wertpapiersparplan, etf sparplan",
    "insurance": "versicherung, versicherungsbeitrag, haftpflicht, haftpflichtversicherung, hausratversicherung, "
    "kfz-versicherung, lebensversicherung, berufsunfähigkeitsversicherung",
    "children": "kitagebühr, kitagebühren, kitabeitrag, kindergartenbeitrag, elternbeitrag, schulgeld, hortgebühren",
    "taxes": "einkommensteuer, steuernachzahlung, kfz-steuer, kraftfahrzeugsteuer",
    "gifts": "spende, patenschaft",
    "fees": "kontoführung, kontofuehrung, kontoführungsentgelt, kartenentgelt",
}


def _longest_first(lists: dict[str, str]) -> tuple[tuple[str, str], ...]:
    found = ((name.strip(), category) for category, names in lists.items() for name in names.split(","))
    return tuple(sorted(found, key=lambda entry: -len(entry[0])))


# Longer names first: "aldi talk" is no supermarket, "enbw mobility" no electricity bill
MERCHANTS = _longest_first(_LIST)
PURPOSES = _longest_first(_PURPOSES)
# How the words end that people call their contracts: "Hausratversicherung", "Garagenmiete"
ENDINGS = (
    ("versicherung", "insurance"),
    ("miete", "housing"),
    ("strom", "energy"),
    ("kredit", "loan"),
    ("steuer", "taxes"),
    ("sparplan", "investing"),
)
