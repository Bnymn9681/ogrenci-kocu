SAMPLE_LECTURE_NOTE = """İşletim Sistemleri - Hafta 6: Süreç Yönetimi ve Kilitlenme (Deadlock)

1. Süreç (Process) ve İş Parçacığı (Thread)
Süreç, bellekte çalışmakta olan bir program örneğidir. Her sürecin kendi adres alanı, program sayacı (PC), yığını (stack) ve açık dosya tanımlayıcıları bulunur. İşletim sistemi her süreci PCB (Process Control Block) adı verilen veri yapısıyla takip eder.
İş parçacığı (thread) ise bir süreç içindeki en küçük yürütme birimidir. Aynı sürece ait thread'ler bellek alanını (heap ve global değişkenleri) paylaşır ancak her birinin kendi yığını ve yazmaç (register) değerleri vardır. Bu nedenle thread'ler arası bağlam değişimi (context switch), süreçler arası bağlam değişiminden daha hızlıdır.

2. Süreç Durumları
Bir süreç yaşam döngüsü boyunca beş temel durumdan geçer: Yeni (New), Hazır (Ready), Çalışıyor (Running), Bekliyor (Waiting/Blocked) ve Sonlandı (Terminated). Bir süreç G/Ç (I/O) isteği yaptığında Çalışıyor durumundan Bekliyor durumuna geçer; G/Ç tamamlandığında doğrudan Çalışıyor değil, Hazır kuyruğuna döner.

3. Kilitlenme (Deadlock) ve Coffman Koşulları
Kilitlenme, iki veya daha fazla sürecin birbirlerinin tuttuğu kaynakları süresiz olarak beklemesi durumudur. Bir sistemde deadlock oluşabilmesi için aşağıdaki dört Coffman koşulunun aynı anda sağlanması gerekir:
- Karşılıklı Dışlama (Mutual Exclusion): En az bir kaynak paylaşılamaz nitelikte olmalıdır; aynı anda yalnızca bir süreç kullanabilir.
- Tut ve Bekle (Hold and Wait): En az bir kaynağı elinde tutan bir süreç, başka süreçlerin tuttuğu ek kaynakları beklemelidir.
- Kesintisizlik / Geri Alınamama (No Preemption): Kaynaklar, onları tutan süreç tarafından gönüllü olarak bırakılmadıkça zorla geri alınamaz.
- Döngüsel Bekleme (Circular Wait): P0, P1'in tuttuğu kaynağı; P1, P2'nin tuttuğu kaynağı; ... Pn de P0'ın tuttuğu kaynağı bekleyecek şekilde kapalı bir bekleme zinciri oluşmalıdır.

4. Deadlock ile Başa Çıkma Yöntemleri
- Önleme (Prevention): Dört Coffman koşulundan en az birinin oluşmasını yapısal olarak engellemek (örneğin tüm kaynaklara artan sıra numarası verip yalnızca artan sırada talep edilmesini zorunlu kılarak döngüsel beklemeyi kırmak).
- Kaçınma (Avoidance): Sistemin her kaynak tahsisinde güvenli durumda (safe state) kalmasını sağlamak. Banker's Algorithm bu yaklaşımın klasik örneğidir; süreçlerin maksimum kaynak ihtiyacının önceden bilinmesini gerektirir.
- Tespit ve Kurtarma (Detection & Recovery): Kilitlenmenin oluşmasına izin verip kaynak tahsis grafiğiyle tespit etmek, ardından süreç sonlandırma veya kaynak geri alma ile sistemi kurtarmak.
- Göz Ardı Etme (Ostrich Algorithm): Deadlock nadir görülüyorsa maliyeti düşürmek için işletim sisteminin özel bir önlem almaması (birçok genel amaçlı işletim sisteminde kullanılır).
"""
