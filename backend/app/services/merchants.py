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
    "gasthof, café, cafe, eiscafe, eisdiele",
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
    "leisure": "decathlon, thalia, hugendubel, kino, cinemaxx, cinestar, uci kinowelt, fitx, mcfit, "
    "urban sports, urbansports, steam, nintendo, playstation, eventim, schwimmbad, hallenbad, bouldern, boulderhalle, "
    "alpenverein, sportverein, tierpark, zoo",
    "travel": "booking.com, airbnb, lufthansa, ryanair, eurowings, easyjet, condor, tui, "
    "deutsche jugendherberge, jugendherberge, hotel, camping, campingplatz, fewo-direkt",
    "gifts": "aktion deutschland hilft, unicef, ärzte ohne grenzen, deutsches rotes kreuz, sos-kinderdorf, "
    "sos kinderdorf, brot welt, blume, fleurop",
    "taxes": "finanzamt, bundeskasse, finanzkasse, stadtkasse, gemeindekasse, landeskasse",
    "cash": "bargeldauszahlung, geldautomat, bargeldabhebung",
}
# Longer names first: "aldi talk" is no supermarket, "enbw mobility" no electricity bill
MERCHANTS: tuple[tuple[str, str], ...] = tuple(
    sorted(
        ((name.strip(), category) for category, names in _LIST.items() for name in names.split(",")),
        key=lambda entry: -len(entry[0]),
    )
)
