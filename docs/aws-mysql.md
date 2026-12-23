# SWE 307 • Issue #3 • EC2-2 ve MySQL

NiFi bu sunucudan emp ve dept tablolarını okur. Yükleme bir defalıktır. Bu veri setinde tam 4 departman ve 14 çalışan beklenir. Yükleme ve --verify eksik veya fazla kayıtları bağlantı kurulmadan reddeder.
Yükleyici Ubuntu 24.04 üzerinde Bash ile çalışır. Hocanın verdiği dept.csv ve emp.csv dosyalarını repo dışında tut. Windows örneğinde bunlar Downloads altında dept (1).csv ve emp (1).csv adlarıyla bulunur.

Mevcut EC2 üzerinde şema ve ilk yükleme tamamlandı. Aynı veriyi kontrol etmek için yalnızca --verify kullan. Aşağıdaki kurulum adımları yeni bir sunucu içindir.

## 1. AWS ve bağlantı

1. AWS Console'da ekip bölgesini ve VPC'yi seç. Hesabın kredi durumunu ve [maliyeti](https://calculator.aws/) kontrol et. EC2 çalışma süresi, EBS, genel IPv4 ve veri transferini hesaba kat. Ekip maliyeti onaylamadan başlatma.
2. EC2 > Launch instance ile ayrı bir Ubuntu Server 24.04 LTS örneği seç. Örnek ad bigdata-mysql, örnek boyut t3.micro, 8 GiB gp3. SSH erişimi için ulaşılabilir alt ağ ve anahtar çifti seç. Özel anahtarı repo dışında tut. EC2 başlatma, görüntüleme, durdurma, sonlandırma, gerekli güvenlik grubu ve anahtar çifti işlemleri için AWS yetkisi gerekir. Uygulama AWS anahtarı kullanmaz.
3. [Security Group](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-rules-reference.html) gelen TCP 22 için kendi IP adresini /32 ile sınırla. NiFi başka bir makinedeyse tüneli kuracak makinenin IP adresine veya aynı VPC'deki güvenlik grubuna da SSH izni ver. Paket indirmek için dış erişim gerekir. MySQL yalnızca 127.0.0.1 üzerinde dinler. 3306 için gelen kural ekleme.
4. Windows PowerShell'de repo kökünden çalıştır. Adres ve anahtar yolunu kendi ortamına göre ayarla. İlk SSH bağlantısında sunucu anahtarının parmak izini EC2 konsolundan doğrula.

```powershell
$EC2_HOST = 'EC2_DNS_ADRESI'
$KEY = "$HOME/Downloads/bigdata-mysql-key.pem"
ssh -i "$KEY" "ubuntu@$EC2_HOST" "mkdir -p ~/aws-mysql"
scp -i "$KEY" ./scripts/mysql/load.py ./scripts/mysql/init_schema.sql ./scripts/mysql/requirements.txt "ubuntu@${EC2_HOST}:~/aws-mysql/"
scp -i "$KEY" "$HOME/Downloads/dept (1).csv" "ubuntu@${EC2_HOST}:~/aws-mysql/dept.csv"
scp -i "$KEY" "$HOME/Downloads/emp (1).csv" "ubuntu@${EC2_HOST}:~/aws-mysql/emp.csv"
ssh -i "$KEY" "ubuntu@$EC2_HOST"
```

Sadece temiz proje klasörünü kopyala. Gizli dosyaları ve yerel sanal ortamı dışarıda tut.

## 2. EC2 terminalinde kurulum

```bash
cd ~/aws-mysql
sudo apt update
sudo apt install -y mysql-server python3-venv
sudo systemctl enable --now mysql
sudo ss -lntp | grep 3306
sudo mysql -e 'CREATE DATABASE swe307_26 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci'
sudo mysql swe307_26 < init_schema.sql
sudo mysql
```

3306 için 127.0.0.1 görmelisin. Gerekirse /etc/mysql/mysql.conf.d/mysqld.cnf içinde
bind-address = 127.0.0.1 ayarla ve sudo systemctl restart mysql çalıştır.
Şemayı boş veritabanında bir kez kur. DDL ayrı çalışır, yarıda kalırsa SHOW TABLES ve SHOW CREATE TABLE ile kurulumu kontrol et.

MySQL istemcisinde aşağıdaki komutları çalıştır. Üretilen iki ayrı parolayı parola yöneticisine al. Çıktıyı ekran görüntüsüne, Git'e veya grup sohbetine koyma.

```sql
CREATE USER 'loader'@'localhost' IDENTIFIED BY RANDOM PASSWORD REQUIRE SSL;
GRANT SELECT, INSERT ON swe307_26.* TO 'loader'@'localhost';
CREATE USER 'nifi_reader'@'localhost' IDENTIFIED BY RANDOM PASSWORD REQUIRE SSL;
GRANT SELECT ON swe307_26.emp TO 'nifi_reader'@'localhost';
GRANT SELECT ON swe307_26.dept TO 'nifi_reader'@'localhost';
EXIT
```

## 3. CSV aktarımı ve kalıcı kayıt kontrolü

```bash
python3 -m venv ~/.venvs/swe307
source ~/.venvs/swe307/bin/activate
python -m pip install -r requirements.txt
export MYSQL_HOST=127.0.0.1 MYSQL_PORT=3306 MYSQL_DATABASE=swe307_26
export MYSQL_USER=loader MYSQL_TIMEOUT=5
read -rs -p 'Loader parolası: ' MYSQL_PASSWORD
```

Komutu çalıştırdıktan sonra gizli isteme parolayı gir ve Enter tuşuna bas. Ardından aşağıdaki bloğu çalıştır.

```bash
echo
export MYSQL_PASSWORD
python load.py && python load.py --verify
unset MYSQL_PASSWORD
```

Beklenen iki satır “Committed dept=4 emp=14” ve “Verified dept=4 emp=14”.
İkinci komut yeni bağlantı açar ve her alanı karşılaştırır. Başka bir CSV dizini için
her iki komuta da --dir DIZIN ekle. Dosya adları dept.csv ve emp.csv olmalı.

scripts/mysql/.env.example yalnızca değişken adlarını gösterir. Betik .env dosyası okumaz.
MYSQL_HOST, MYSQL_DATABASE, MYSQL_USER ve MYSQL_PASSWORD zorunlu.
MYSQL_PORT varsayılan 3306, MYSQL_TIMEOUT bağlantı için 5 saniye (1–120).
Yerel bağlantı dışında MYSQL_SSL_CA güvenilir CA dosyası olmalı ve sunucu adı
sertifikayla eşleşmeli. Bu kurulumda yükleyici EC2 içinde çalışır. Veritabanı
adını değiştirirsen SQL yetkilerini ve JDBC adresini de güncelle.

### Veri kuralları

- init_schema.sql sütun sırası CSV başlıklarıyla aynıdır. dept.deptno ve emp.empno birincil anahtardır. emp.deptno departmana, emp.mgr yöneticinin empno değerine bağlanır. Önce departmanlar, ardından yöneticiler ve çalışanlar yüklenir.
- hiredate İngilizce gün-AY-yıl biçiminden DATE'e çevrilir. sal ve comm DECIMAL(10,2) olur. Boş mgr ve comm NULL, açık 0 sıfır kalır. img dosya adıdır. Metinlerin dış boşlukları temizlenir.
- İki dosya tek InnoDB işlemidir. Eksik başlık, boş dosya, bozuk alan, yinelenen anahtar, geçersiz ilişki veya yönetici döngüsü aktarımı durdurur. Dosyalardaki kayıtlar tabloların tamamını temsil eder. Ek satır varsa karşılaştırma başarısız olur. Otomatik silme, güncelleme veya satır atlama yoktur.
- Parametreli INSERT ve tüm satırların kontrolü başarılı olursa COMMIT yapılır. Sorgu hatasında ROLLBACK denenir. Hatalar stderr'e yazılır ve çıkış kodu sıfırdan farklı olur. COMMIT sırasında bağlantı koparsa sonuç belirsizdir. Bağlantı dönünce önce --verify kullan, kayıtları incelemeden yeniden yükleme.

## EC2 üzerinde doğrulanan sonuçlar • 19 Aralık 2026

Stockholm (eu-north-1b), t3.micro, Ubuntu 24.04.5 LTS, MySQL 8.0.46.
Aşağıdaki sonuçlar sunucudaki terminal çıktılarından alınmıştır.

| Kontrol | Gözlenen sonuç |
|---|---|
| MySQL servisi | active (running), enabled |
| İlk yükleme | Committed dept=4 emp=14 |
| Ayrı bağlantıda CSV karşılaştırması | Verified dept=4 emp=14 |
| emp ve dept INNER JOIN | 14 satır |
| LEFT JOIN ile çalışan sayıları | ACCOUNTING 3, RESEARCH 5, SALES 6, OPERATIONS 0 |
| Yerel MySQL istemcisi | nifi_reader@localhost, emp 14, dept 4 |
| SHOW GRANTS | USAGE, yalnızca emp ve dept üzerinde SELECT |
| Ssl_cipher | TLS_AES_256_GCM_SHA384 |

Yerel testi tekrar etmek için EC2 terminalinde çalıştır.

```bash
mysql --ssl-mode=REQUIRED -h 127.0.0.1 -P 3306 -u nifi_reader -p swe307_26
```

MySQL istemcisinde şu sorguları çalıştır.

```sql
SELECT CURRENT_USER();
SHOW GRANTS;
SHOW SESSION STATUS LIKE 'Ssl_cipher';
SELECT COUNT(*) FROM emp;
SELECT COUNT(*) FROM dept;
SELECT COUNT(*) FROM emp JOIN dept USING (deptno);
EXIT
```

## 4. NiFi ekibine bağlantı testi

Ekip 22 Aralık 2026'da Issue #2 kapsamında MySQL → Apache NiFi → HDFS → Hive aktarımını doğruladı.
MySQL'deki 18 kaydın tamamı HDFS ve Hive'a ulaştı. HDFS üzerindeki `errors` dizininde reddedilen kayıt yoktu.

| Tablo | MySQL | HDFS | Hive |
|---|---:|---:|---:|
| Çalışanlar (`emp`) | 14 | 14 | 14 |
| Departmanlar (`dept`) | 4 | 4 | 4 |

[Aktarım sonuçları ve Hive kontrolleri](hadoop-hive.md#integration-status)

### SSH tüneliyle bağlantıyı tekrar test etme

İlk bölümdeki yönetici anahtarını yalnızca sistem yöneticisi kullanır. NiFi ekibi
kendi anahtar çiftini oluşturur ve yalnızca açık anahtarı (.pub) yöneticiye iletir.
Yönetici anahtarın parmak izini ayrı kanaldan doğrular. TCP 22 kaynağını tünel
istemcisinin güncel IP adresiyle sınırla. TCP 3306 için dışarıya izin verme.

EC2 yöneticisi aşağıdaki komutla sudo yetkisi olmayan ayrı bir Linux hesabı oluşturur.
Anahtarı eklemeden önce erişim kısıtlarını etkinleştir.

```bash
sudo adduser --disabled-password --gecos "" --shell /usr/sbin/nologin nifi_tunnel
```

Mevcut yönetici oturumunu açık tut. Aşağıdaki bloğu /etc/ssh/sshd_config
dosyasının sonuna bir kez ekle. MaxSessions 0 kabuk ve SFTP oturumlarını kapatır.
Yerel yönlendirme yalnızca IPv4 döngü adresindeki MySQL portuna ulaşabilir.

```text
Match User nifi_tunnel
    AuthenticationMethods publickey
    AllowTcpForwarding local
    PermitOpen 127.0.0.1:3306
    AllowStreamLocalForwarding no
    AllowAgentForwarding no
    X11Forwarding no
    PermitTTY no
    PermitTunnel no
    PermitUserRC no
    MaxSessions 0
```

Ayarları doğrula. Çıktıda maxsessions 0, allowtcpforwarding local ve
permitopen 127.0.0.1:3306 değerlerini görmeden hizmeti yeniden yükleme.

```bash
sudo sshd -t
sudo sshd -T -C user=nifi_tunnel,host=localhost,addr=127.0.0.1 | grep -E 'maxsessions|allowtcpforwarding|permitopen'
```

Doğrulama başarılıysa yönetici, doğrulanmış açık anahtarın bulunduğu dizinden çalıştırır.

```bash
sudo systemctl reload ssh &&
sudo install -d -m 700 -o nifi_tunnel -g nifi_tunnel /home/nifi_tunnel/.ssh &&
sudo install -m 600 -o nifi_tunnel -g nifi_tunnel nifi_tunnel.pub /home/nifi_tunnel/.ssh/authorized_keys
```

NiFi makinesinde kendi özel anahtarının yolunu ve EC2 adresini ayarla.
İlk bağlantıda sunucu parmak izini doğrula. Docker kullanılıyorsa tünel NiFi
ile aynı ağ ad alanında çalışmalı. Yerel 13306 portunu dış ağa açma.

```powershell
$EC2_HOST = 'EC2_DNS_ADRESI'
$TUNNEL_KEY = "$HOME/.ssh/nifi_tunnel"
ssh -i "$TUNNEL_KEY" -o IdentitiesOnly=yes -o ExitOnForwardFailure=yes -N -L 127.0.0.1:13306:127.0.0.1:3306 "nifi_tunnel@$EC2_HOST"
```

Tüneli açık tut. Aynı makinede ikinci terminalden test et.

```bash
mysql --ssl-mode=REQUIRED -h 127.0.0.1 -P 13306 -u nifi_reader -p swe307_26
```

```sql
SELECT d.deptno, COUNT(e.empno) AS employees
FROM dept d LEFT JOIN emp e ON d.deptno=e.deptno
GROUP BY d.deptno ORDER BY d.deptno;
SELECT empno,ename,job,mgr,CAST(hiredate AS CHAR) AS hiredate,sal,comm,deptno,img FROM emp ORDER BY empno;
SELECT deptno,dname,loc FROM dept ORDER BY deptno;
```

Beklenen dağılım 10 → 3, 20 → 5, 30 → 6, 40 → 0.
İkinci sorgu hocanın Hive sırasını korur ve tarihi YYYY-MM-DD metni olarak verir.

NiFi DBCPConnectionPool için URL jdbc:mysql://127.0.0.1:13306/swe307_26?sslMode=REQUIRED,
sürücü com.mysql.cj.jdbc.Driver, kullanıcı nifi_reader. Hocanın örnek JAR konumu
file:///usr/share/java/mysql-connector-java-8.4.0.jar. NiFi makinesindeki gerçek yolu kullan.
Parolayı NiFi hassas parametresinde sakla. ExecuteSQL ile son iki sorguyu ayrı dene.
Ekip yalnızca okuma parolasını güvenli kanaldan almalı.

## 5. Hata testleri

Yerel birim testleri için repo kökünde şu komutları çalıştır. Testler geçici CSV dosyaları ve sahte veritabanı bağlantısı kullanır. AWS erişimi gerekmez.

```powershell
python -m pip install -r scripts/mysql/requirements.txt
python -B tests/mysql/test_mysql.py -v
```

11 test arasında 13 çalışan, çalışanı olmayan bir departmanın eksilmesi, fazla
kayıt, yinelenen kimlik, geçersiz tutar, bağlantı hatası, COMMIT sırasında
bağlantı kaybı ve satır sayısı aynı kaldığında alan uyuşmazlığı bulunur.
COMMIT hatası birim testinde simüle edilir. Bağlantı koptuğunda sunucunun
kesin durumunu belirlemek için yeni bağlantıda --verify çalıştır.

### Gerçek MySQL işlem testi

Repo kökünde, ayrı bir yerel MySQL test sunucusunda çalıştır. Bu örnekte
yönetici Ubuntu üzerinden bağlanır. Test, yalnızca 127.0.0.1 üzerindeki boş
swe307_pr7_test tablolarında çalışır. Her tekrar için temiz test ortamı kullan.
Başarılı test 18 satırı inceleme için bırakır. Uygulama veritabanına dokunmaz.

```bash
sudo mysql -e 'CREATE DATABASE swe307_pr7_test'
sudo mysql swe307_pr7_test < scripts/mysql/init_schema.sql
sudo mysql
```

```sql
CREATE USER 'pr7test'@'localhost' IDENTIFIED BY RANDOM PASSWORD REQUIRE SSL;
GRANT SELECT, INSERT ON swe307_pr7_test.* TO 'pr7test'@'localhost';
EXIT
```

Etkin Python ortamında bağımlılığı kur. CSV_DIR içinde emp.csv ve dept.csv olmalı.

```bash
python -m pip install -r scripts/mysql/requirements.txt
export MYSQL_HOST=127.0.0.1 MYSQL_PORT=3306 MYSQL_USER=pr7test MYSQL_DATABASE=swe307_pr7_test
CSV_DIR="$HOME/aws-mysql"
read -rs -p 'Test parolası: ' MYSQL_PASSWORD
```

Parolayı gizli isteme girdikten sonra çalıştır.

```bash
export MYSQL_PASSWORD
python -B tests/mysql/integration_mysql.py --dir "$CSV_DIR"
unset MYSQL_PASSWORD
```

**20 Aralık 2026 • Yerel MySQL Community Server, InnoDB, Python 3.12, TCP 43306**

Bu koşu yukarıdaki EC2 8.0.46 kurulumundan ayrı bir test sunucusunda yapıldı.
Test, CSV doğrulamasından sonra son çalışanın yabancı anahtarını değiştirir.
Böylece 4 departman ve 13 çalışan eklendikten sonra InnoDB işlemi reddeder.
Her aşamadaki sayım ayrı bir bağlantıdan okunur. Son adım tüm alanları karşılaştırır.

```text
MySQL 8.4.13, Connector/Python 26.10.0
invalid deptno on employee 14: PASS errno=1452 committed(dept,emp)=(0, 0)
invalid mgr on employee 14: PASS errno=1452 committed(dept,emp)=(0, 0)
PASS commit (4, 14)
duplicate: PASS errno=1062 committed(dept,emp)=(4, 14)
PASS full verification after duplicate
```

Test sonrası tek kullanımlık sunucuyu kapat. Sunum sonrası ekip ile EC2'yi
durdur veya verileri koruduktan sonra sonlandır. Kalan disk ve IP maliyetlerini kontrol et.
