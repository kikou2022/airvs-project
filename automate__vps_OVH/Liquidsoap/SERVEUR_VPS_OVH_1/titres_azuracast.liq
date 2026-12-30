# Injecte les titres d'une station AzuraCast (API nowplaying) dans une source.
# Usage : azuracast7 = suivre_titres("https://.../api/nowplaying/7", azuracast7)
def suivre_titres(adresse, s) =
  s = insert_metadata(s)
  dernier = ref("")

  def maj() =
    try
      data = http.get(timeout=5., adresse)
      let json.parse (d : {now_playing: {song: {artist: string, title: string}}}) = data
      song = d.now_playing.song
      cle = "#{song.artist} - #{song.title}"
      if cle != dernier() then
        dernier := cle
        s.insert_metadata([("artist", song.artist), ("title", song.title)])
        log("Titre : #{cle}")
      end
    catch err do
      log("Titres indisponibles : #{err}")
    end
  end

  thread.run(every=10., maj)
  s
end
