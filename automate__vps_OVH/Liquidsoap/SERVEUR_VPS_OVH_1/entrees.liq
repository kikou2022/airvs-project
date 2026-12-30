################# PRODUCTIONS VIA AZURACAST 6 ET 7 (À CONSERVER EN AUTOMATIQUE POUR ENREGISTREMENT DE LA PIGE)  ####################

# Source AzuraCast 7
azuracast7 = input.ffmpeg(
  id="azuracast7",
  max_buffer=10.,
  int_args=[("icy",0)],
  "https://azuracast.2026.airvs.fr:8010/radio.mp3"
)

azuracast7.on_error(
  synchronous=false,
  fun(err) -> log("⚠️ AZURACAST 7 HORS LIGNE : #{err}")
)

%include "titres_azuracast.liq"
azuracast7 = suivre_titres("https://azuracast.2026.airvs.fr/api/nowplaying/7", azuracast7)

## Décrochage automatique DEPUIS STUDIO1 sur VPS OVH 1 ################################
studio1 = input.harbor(
  id="studio1",
  "stream9",
  port=8005,
  password="idylle2013@SL",
  user="source",
  on_connect=fun(_) -> log("🎤 STUDIO 1 connecté (harbor)"),
  on_disconnect=fun() -> log("🎤 STUDIO 1 déconnecté (harbor)")
)

# Buffer : 2s de pré-buffer, max 10s
studio1 = buffer(studio1, buffer=5., max=10.)

# NE PAS METTRE mksafe ici - on veut que studio1 soit "not ready" quand déconnecté
# Le fallback utilisera azuracast7 à la place