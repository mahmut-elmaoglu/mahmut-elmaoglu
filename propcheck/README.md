# PropCheck for Blender

Blender'da bir oyun modelini dışa aktarmadan önce kontrol et. PropCheck modeli değiştirmez, yalnızca raporlar. İnternet bağlantısı veya ek Python paketi gerekmez.

[PropCheck v1.0.0 ZIP'ini indir](dist/propcheck-1.0.0.zip?raw=1)

## Kurulum

1. ZIP'i **açmadan**, Blender'da **Edit → Preferences → Get Extensions → Install from Disk** ile seç.
2. 3D Viewport'ta **N** tuşuna bas ve **PropCheck** sekmesine geç.
3. **Selected Only** ile yalnızca seçili nesneleri tara. Tüm etkin View Layer'daki mesh'leri taramak için kutuyu kapat. **Audit Meshes**'e bas.
4. **Save PropCheck Report** ile JSON (ayrıntılı) veya CSV (Excel ve diğer tablolarda açmak için) kaydet. Sahne değişirse kontrolü yeniden çalıştır.

## Kontroller

- Modifiers uygulandıktan sonraki değerlendirilen geometride üçgen sayısı, UV katmanı, malzeme yuvaları ve dünya eksenlerine göre boyut.
- Nesne başına ayarlanabilir üçgen bütçesi, boş geometri ve bulunamayan harici dosya dokuları. Ambalajlı ve gömülü Blender görüntüleri eksik sayılmaz.
- Uygulanmamış ölçek ve dönüş, negatif/aynalanmış dönüşüm, tabana oturmayan origin. Bunlar hata değil, dışa aktarmadan önce bakılacak yerler olabilir.
- Metrik veya Imperial birim ayarı varsa sahne ölçeğinden metreye dönüştürme; birim sistemi kapalıysa bir Blender birimini bir metre varsayar.

Bir kontrol raporu, motor uyumluluğunun garantisi değildir. UV çakışması, görsel kalite, performans, rig ve çarpışma yapıları bu sürümün kapsamı dışında. İlişkili görüntü düğümleri gerçek dosya erişimi açısından incelenir; görüntü dizileri ve videolar bu kontrolde doğrulanmaz.

## Doğrulama

Paket Blender 4.3.2 ve Windows üzerinde Blender 5.3.0’da (02f0899d78e3) ayrı test profillerine kuruldu. Boş sahne, eksik harici doku, UV, metre dönüşümü, dönüş/ölçek ve üçgen bütçesi test edildi. JSON ve CSV çıktıları Blender'ın kendi operatörüyle yazılıp tekrar okundu. Ayrıca beş gerçek ABYSS Cargo Bay GLB'si Blender'a aktarılıp tarandı; modellerin beklenen üçgen sayıları eşleşti ve gömülü dokular yanlışlıkla eksik sayılmadı. ABYSS modelleri bu eklentiye dahil değildir.

Kaynak kodu değiştirdiğinde paketi yeniden oluştur:

```sh
blender --command extension validate ./extension
blender --command extension build --source-dir ./extension --output-dir ./dist
```

Etkin eklentiyle test çalıştırma:

```sh
blender --background --python-exit-code 1 --python tests/test_blender.py
```

## English at a glance

A read-only mesh preflight tool for game props. Audit triangle counts, UVs, material slots, missing disk textures and export transforms; export JSON or CSV. Install the ZIP from disk and open **N → PropCheck** in Object Mode. Built for Blender 4.3+; tested on 4.3.2 and Blender 5.3.0 on Windows.

Source license: [GPL-3.0-or-later](extension/LICENSE).
