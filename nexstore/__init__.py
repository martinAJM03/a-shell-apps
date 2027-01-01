"""NexStore for a-Shell: AltSource repos, NexCerts and signing library.

A port of NexStore (https://github.com/NexSideloading/NexStore) to a-Shell:
Python serves a local page in a-Shell's web view, like BariStore.
"""

VERSION = "1.0.0"
REPOSITORY = "martinAJM03/a-shell-apps"
BRANCH = "main"
RAW_BASE = "https://raw.githubusercontent.com/%s/%s/" % (REPOSITORY, BRANCH)
INSTALL_URL = RAW_BASE + "nexstore/install.sh"

# NexStore's own AltSource repository, used as the first source.
DEFAULT_SOURCE_URL = "https://raw.githubusercontent.com/NexSideloading/NexStore/main/app-repo.json"

# NexCerts API, as used by NexStore's NexCerts.swift.
NEXCERTS_API = "https://sideloading.net/api/certificates"
NEXCERTS_LIST_URL = NEXCERTS_API + "/list/all"
CERT_CHECKER_URL = "https://sideloading.net/api/certchecker/checkCert"

MAX_SOURCE = 2 << 20

# NexStore's "Featured" recommended repositories (SourcesAddView.swift),
# with the NexStore repository on the NexSideloading organisation.
RECOMMENDED_SOURCES = [
    "https://raw.githubusercontent.com/NexSideloading/NexStore/main/app-repo.json",
    "https://raw.githubusercontent.com/Aidoku/Aidoku/altstore/apps.json",
    "https://github.com/chachillie/Flycast-iOS/raw/main/flycast-ios.json",
    "https://xitrix.github.io/iTorrent/AltStore.json",
    "https://altstore.oatmealdome.me/",
    "https://raw.githubusercontent.com/LiveContainer/LiveContainer/refs/heads/main/apps.json",
    "https://alt.crystall1ne.dev/",
    "https://pokemmo.com/altstore/",
    "https://provenance-emu.com/apps.json",
    "https://community-apps.sidestore.io/sidecommunity.json",
    "https://alt.getutm.app",
    "https://raw.githubusercontent.com/paigely/Navic/refs/heads/master/app-repo.json",
    "https://stikdebug.xyz/index.json",
    "https://apps.manicemu.site/altstore",
]
