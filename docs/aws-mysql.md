# SWE 307 • Issue #3 • EC2-2 ve MySQL

NiFi bu sunucudan emp ve dept tablolarını okur. Yükleme bir defalıktır.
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

Uzak NiFi/JDBC testi henüz yapılmadı. Aşağıdaki örnekte tünel, NiFi ile aynı makinede açılır.

NiFi'nin çalıştığı makinede, yetkili SSH kullanıcısı kendi anahtarıyla tüneli açar.
EC2_HOST ve KEY o makinede tanımlanmalı. Özel anahtar paylaşma. NiFi Docker'daysa
127.0.0.1 konteyneri gösterir. Tünel NiFi ile aynı ağ ortamında çalışmalı.

```powershell
ssh -i "$KEY" -o ExitOnForwardFailure=yes -N -L 127.0.0.1:13306:127.0.0.1:3306 "ubuntu@$EC2_HOST"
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

Aşağıdaki veritabanı testlerini EC2 üzerinde ~/aws-mysql içinde yap. Loader ortam değişkenleri tanımlıyken çalıştır. Her denemeden sonra echo $? ile kontrol et.

- MYSQL_PORT=0 python load.py yapılandırma hatası verir.
- MYSQL_PORT=43307 python load.py --verify port boşsa bağlantı hatası verir.
- Dolu tablolarda python load.py tekrar çalıştırılınca 1062 beklenir. python load.py --verify yine başarılı olmalı.
- Geri alma testi için ayrı, boş bir test veritabanında aynı şemayı ve loader yetkisini hazırla. Yönetici olarak test veritabanında aşağıdaki tetikleyiciyi oluştur.

```sql
CREATE TRIGGER reject_test BEFORE INSERT ON emp FOR EACH ROW
SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='test';
```

MYSQL_DATABASE değişkenini test veritabanına ayarlayıp python load.py çalıştır.
1644 hatası sonrası yeni bağlantıda SELECT (SELECT COUNT(*) FROM dept), COUNT(*) FROM emp;
sonucu 0 ve 0 olmalı. Test veritabanında DROP TRIGGER reject_test; çalıştırıp aktarımı tekrarla.
İş bitince test yetkilerini kaldır. Sunum sonrası ekip ile EC2'yi durdur veya verileri koruduktan sonra sonlandır. Kalan disk ve IP maliyetlerini kontrol et.
