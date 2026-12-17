# EnglishRobotAI: gizli YouTube testi

Bu test canlı yayın düzenini, Buffer bağlantılarını ve Cloudinary temizliğini değiştirmez. Otomatik tetikleyici yoktur. Test videosu gizli kalır, yayın saati verilmez ve abonelere bildirim gitmez.

1. Windows'ta GitHub'dan yalnızca `youtube_pilot.py` dosyasını indir. EnglishRobotAI için Google Cloud'dan daha önce indirdiğin **Desktop app** OAuth JSON dosyasını kullan. YouTube Data API v3 açık, mevcut External proje **In production** olmalı. Zaten kullanılan projeyi sırf bu test için değiştirme.
2. YouTube'da doğru EnglishRobotAI kanalına geç. [Gelişmiş ayarlar](https://www.youtube.com/account_advanced) sayfasındaki `UC...` kanal kimliğini kullan. Oturum açarken yalnızca bu kanalı seç.
3. PowerShell'de (yolları kendi dosyalarına göre değiştir):

   ```powershell
   py -m pip install "google-api-python-client>=2,<3" "google-auth-oauthlib>=1,<2"
   py "$HOME\Downloads\youtube_pilot.py" authorize --client-json "$HOME\Downloads\client_secret.json" --channel-id "UC_KANAL_KIMLIGI" --output "$HOME\englishrobotai-youtube-secret.json"
   ```

4. Oluşan JSON'un **tamamını** [bu deponun GitHub Actions Secrets ayarlarında](https://github.com/englishrobotai-create/EnglishTeacher/settings/secrets/actions) **YOUTUBE_PILOT_OAUTH** adlı yeni bir **repository secret** olarak kaydet. Dosyaları veya anahtarları sohbete göndermeyin ve depoya yüklemeyin.
5. İş akışı varsayılan dala alındıktan sonra Actions'ta **EnglishRobotAI YouTube private test** → **Run workflow**. Örnek hazırlanmış ders: tarih `2026-12-06`, saat `17`. Gizli yükleme kutusu işaretlenmeden video yüklenmez. Bir kez çalıştırın. Bir sorun olursa tekrar etmeden önce YouTube Studio'yu kontrol edin.
6. Studio'da videonun doğru kanalda ve **Gizli** olarak göründüğünü doğrulayın. Daha sonra Buffer'da gelecekteki YouTube gönderileri ve yinelenen yayın riski kontrol edilmeli. Canlı geçişte YouTube doğrulaması Cloudinary temizliğine ayrıca bağlanmalı; YouTube yayını doğrulanmadan hiçbir dosya silinmemeli.

OAuth erişimi: `youtube.upload` gizli video yükler; `youtube.readonly` doğru kanalı ve gizliliği doğrular.

### Windows'ta kanal bağlantısını tamamlama

[Windows bağlantı aracını indir](https://raw.githubusercontent.com/englishrobotai-create/EnglishTeacher/main/tools/connect_youtube.ps1). Python 3 kurulu bilgisayarda PowerShell üzerinden indirdiğin dosyayı çalıştır. Dosya seçim ekranında bu projenin Google Cloud **Desktop app** OAuth JSON dosyasını seç ve açılan Google ekranında English Teacher kanalına izin ver. Araç, projenin sitesindeki kanal kimliğini ve bir gizli test videosunu doğrular. Aynı gizli test zaten varsa onu kullanır. GitHub CLI yetkiliyse erişimi doğrudan bu deponun Actions secret alanına kaydeder. Diğer durumda doğru GitHub ayarını açar ve ekrana yalnızca yerel dosyanın yolunu yazar. Google veya GitHub erişim bilgisini sohbete gönderme.

13.00 dersi Instagram, TikTok ve Daily English Facebook sayfasına gider. 16.00 ve 19.00 dersleri aynı üç Buffer kanalına ek olarak **English Teacher YouTube Shorts** iş akışıyla YouTube'a planlanır. Saatler İstanbul saatidir. Bağlantı kontrolü için bu iş akışında `check`, belirli dersin yayın durumunu okumak için `verify` seçilir. Sonucu belirsiz bir denemede aynı ders otomatik olarak yeniden yüklenmez. İlgili video ve saat önce Studio'dan kontrol edilir.
