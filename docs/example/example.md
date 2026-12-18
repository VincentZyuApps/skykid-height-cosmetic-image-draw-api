# /img/render 本地请求示例

下面示例都请求本机默认服务地址 `http://127.0.0.1:60704/img/render`。

以下示例保留部分旧中文名以验证兼容性。当前整名和紧凑标识见 `assets/cosmetic/json/cosmetic.json`。URL 参数已做编码，可以直接复制请求。

## 匹配方式说明

推荐使用 `{item}_id` 和完整数字 ID。旧版整图参数 `{item}_name` 暂时保留，以下列出过渡用法。

| 写法 | 示例 | 说明 |
| --- | --- | --- |
| 数字 ID | `body_id=9501707` | 最稳定，推荐机器调用。 |
| 中文名 `name_cn` | `body_name=经典短裙` | 可用完整名、该部位唯一的本体名。重名时请按 ID 区分。 |
| 紧凑标识 `name_en_camel` | `body_name=CharSkyKidBodyClassicDress` | 由 internal_name 去除下划线生成，保留大小写与数字。 |
| 内部名 `internal_name` | `body_name=CharSkyKid_Body_ClassicDress` | 来自客户端资源字段，适合和客户端分析结果联动。 |

## 1. 身体用数字 ID：经典短裙

```text
http://127.0.0.1:60704/img/render?body_id=9501707&body-txt_name=true
```

## 2. 身体用中文名 name_cn：经典短裙

```text
http://127.0.0.1:60704/img/render?body_name=%E7%BB%8F%E5%85%B8%E7%9F%AD%E8%A3%99&body-txt_name=true
```

## 3. 身体用紧凑标识 name_en_camel：CharSkyKidBodyClassicDress

```text
http://127.0.0.1:60704/img/render?body_name=CharSkyKidBodyClassicDress&body-txt_name=true
```

## 4. 身体用 internal_name：CharSkyKid_Body_ClassicDress

```text
http://127.0.0.1:60704/img/render?body_name=CharSkyKid_Body_ClassicDress&body-txt_name=true
```

## 5. 面部用数字 ID：菱形头盔

```text
http://127.0.0.1:60704/img/render?face_name=252652358&face-txt_name=true
```

## 6. 面部用中文名 name_cn：菱形头盔

```text
http://127.0.0.1:60704/img/render?face_name=%E8%8F%B1%E5%BD%A2%E5%A4%B4%E7%9B%94&face-txt_name=true
```

## 7. 面部用紧凑标识 name_en_camel：CharSkyKidMaskElderRain

```text
http://127.0.0.1:60704/img/render?face_name=CharSkyKidMaskElderRain&face-txt_name=true
```

## 8. 面部用 internal_name：CharSkyKid_Mask_ElderRain

```text
http://127.0.0.1:60704/img/render?face_name=CharSkyKid_Mask_ElderRain&face-txt_name=true
```

## 9. 脚部用数字 ID：短绑带凉鞋

```text
http://127.0.0.1:60704/img/render?feet_name=136350340&feet-txt_name=true
```

## 10. 脚部用中文名 name_cn：短绑带凉鞋

```text
http://127.0.0.1:60704/img/render?feet_name=%E7%9F%AD%E7%BB%91%E5%B8%A6%E5%87%89%E9%9E%8B&feet-txt_name=true
```

## 11. 脚部用紧凑标识 name_en_camel：CharSkyKidFeetAP20ShortStraps

```text
http://127.0.0.1:60704/img/render?feet_name=CharSkyKidFeetAP20ShortStraps&feet-txt_name=true
```

## 12. 脚部用 internal_name：CharSkyKid_Feet_AP20ShortStraps

```text
http://127.0.0.1:60704/img/render?feet_name=CharSkyKid_Feet_AP20ShortStraps&feet-txt_name=true
```

## 13. 头发用数字 ID：凌乱卷发

```text
http://127.0.0.1:60704/img/render?hair_name=8842536&hair-txt_name=true
```

## 14. 头发用中文名 name_cn：凌乱卷发

```text
http://127.0.0.1:60704/img/render?hair_name=%E5%87%8C%E4%B9%B1%E5%8D%B7%E5%8F%91&hair-txt_name=true
```

## 15. 头发用紧凑标识 name_en_camel：CharSkyKidHairAP11Messy01

```text
http://127.0.0.1:60704/img/render?hair_name=CharSkyKidHairAP11Messy01&hair-txt_name=true
```

## 16. 头发用 internal_name：CharSkyKid_Hair_AP11Messy_01

```text
http://127.0.0.1:60704/img/render?hair_name=CharSkyKid_Hair_AP11Messy_01&hair-txt_name=true
```

## 17. 帽子用数字 ID：双星季禁阁星环

```text
http://127.0.0.1:60704/img/render?hat_name=42895742&hat-txt_name=true
```

## 18. 帽子用中文名 name_cn：双星季禁阁星环

```text
http://127.0.0.1:60704/img/render?hat_name=%E5%8F%8C%E6%98%9F%E5%AD%A3%E7%A6%81%E9%98%81%E6%98%9F%E7%8E%AF&hat-txt_name=true
```

## 19. 帽子用紧凑标识 name_en_camel：CharSkyKidHatAP27Constellation

```text
http://127.0.0.1:60704/img/render?hat_name=CharSkyKidHatAP27Constellation&hat-txt_name=true
```

## 20. 帽子用 internal_name：CharSkyKid_Hat_AP27Constellation

```text
http://127.0.0.1:60704/img/render?hat_name=CharSkyKid_Hat_AP27Constellation&hat-txt_name=true
```

## 21. 角用数字 ID：黄色短纹图腾

```text
http://127.0.0.1:60704/img/render?horn_name=240329801&horn-txt_name=true
```

## 22. 角用中文名 name_cn：黄色短纹图腾

```text
http://127.0.0.1:60704/img/render?horn_name=%E9%BB%84%E8%89%B2%E7%9F%AD%E7%BA%B9%E5%9B%BE%E8%85%BE&horn-txt_name=true
```

## 23. 角用紧凑标识 name_en_camel：CharSkyKidHornAP25YellowPaint

```text
http://127.0.0.1:60704/img/render?horn_name=CharSkyKidHornAP25YellowPaint&horn-txt_name=true
```

## 24. 角用 internal_name：CharSkyKid_Horn_AP25YellowPaint

```text
http://127.0.0.1:60704/img/render?horn_name=CharSkyKid_Horn_AP25YellowPaint&horn-txt_name=true
```

## 25. 面具用数字 ID：胡鸟面具

```text
http://127.0.0.1:60704/img/render?mask_name=377387846&mask-txt_name=true
```

## 26. 面具用中文名 name_cn：胡鸟面具

```text
http://127.0.0.1:60704/img/render?mask_name=%E8%83%A1%E9%B8%9F%E9%9D%A2%E5%85%B7&mask-txt_name=true
```

## 27. 面具用紧凑标识 name_en_camel：CharSkyKidMaskAP09Pigeon01

```text
http://127.0.0.1:60704/img/render?mask_name=CharSkyKidMaskAP09Pigeon01&mask-txt_name=true
```

## 28. 面具用 internal_name：CharSkyKid_Mask_AP09Pigeon_01

```text
http://127.0.0.1:60704/img/render?mask_name=CharSkyKid_Mask_AP09Pigeon_01&mask-txt_name=true
```

## 29. 颈部用数字 ID：毛绒领子

```text
http://127.0.0.1:60704/img/render?neck_name=111442902&neck-txt_name=true
```

## 30. 颈部用中文名 name_cn：毛绒领子

```text
http://127.0.0.1:60704/img/render?neck_name=%E6%AF%9B%E7%BB%92%E9%A2%86%E5%AD%90&neck-txt_name=true
```

## 31. 颈部用紧凑标识 name_en_camel：CharSkyKidNeckAP12Scales01

```text
http://127.0.0.1:60704/img/render?neck_name=CharSkyKidNeckAP12Scales01&neck-txt_name=true
```

## 32. 颈部用 internal_name：CharSkyKid_Neck_AP12Scales_01

```text
http://127.0.0.1:60704/img/render?neck_name=CharSkyKid_Neck_AP12Scales_01&neck-txt_name=true
```

## 33. 道具用数字 ID：茶杯

```text
http://127.0.0.1:60704/img/render?prop_name=92994870&prop-txt_name=true
```

## 34. 道具用中文名 name_cn：茶杯

```text
http://127.0.0.1:60704/img/render?prop_name=%E8%8C%B6%E6%9D%AF&prop-txt_name=true
```

## 35. 道具用紧凑标识 name_en_camel：CharSkyKidPropTeaBath

```text
http://127.0.0.1:60704/img/render?prop_name=CharSkyKidPropTeaBath&prop-txt_name=true
```

## 36. 道具用 internal_name：CharSkyKid_Prop_TeaBath

```text
http://127.0.0.1:60704/img/render?prop_name=CharSkyKid_Prop_TeaBath&prop-txt_name=true
```

## 37. 翅膀用数字 ID：鱼鳞半边斗篷

```text
http://127.0.0.1:60704/img/render?wing_name=11666630&wing-txt_name=true
```

## 38. 翅膀用中文名 name_cn：鱼鳞半边斗篷

```text
http://127.0.0.1:60704/img/render?wing_name=%E9%B1%BC%E9%B3%9E%E5%8D%8A%E8%BE%B9%E6%96%97%E7%AF%B7&wing-txt_name=true
```

## 39. 翅膀用紧凑标识 name_en_camel：CharSkyKidWingAP13Shoulder01

```text
http://127.0.0.1:60704/img/render?wing_name=CharSkyKidWingAP13Shoulder01&wing-txt_name=true
```

## 40. 翅膀用 internal_name：CharSkyKid_Wing_AP13Shoulder_01

```text
http://127.0.0.1:60704/img/render?wing_name=CharSkyKid_Wing_AP13Shoulder_01&wing-txt_name=true
```

## 41. 十个部位全用数字 ID

```text
http://127.0.0.1:60704/img/render?body_id=9501707&face_name=252652358&feet_name=136350340&hair_name=8842536&hat_name=42895742&horn_name=240329801&mask_name=377387846&neck_name=111442902&prop_name=92994870&wing_name=11666630&body-txt_name=true&face-txt_name=true&feet-txt_name=true&hair-txt_name=true&hat-txt_name=true&horn-txt_name=true&mask-txt_name=true&neck-txt_name=true&prop-txt_name=true&wing-txt_name=true
```

## 42. 十个部位全用中文名 name_cn

```text
http://127.0.0.1:60704/img/render?body_name=%E7%BB%8F%E5%85%B8%E7%9F%AD%E8%A3%99&face_name=%E8%8F%B1%E5%BD%A2%E5%A4%B4%E7%9B%94&feet_name=%E7%9F%AD%E7%BB%91%E5%B8%A6%E5%87%89%E9%9E%8B&hair_name=%E5%87%8C%E4%B9%B1%E5%8D%B7%E5%8F%91&hat_name=%E5%8F%8C%E6%98%9F%E5%AD%A3%E7%A6%81%E9%98%81%E6%98%9F%E7%8E%AF&horn_name=%E9%BB%84%E8%89%B2%E7%9F%AD%E7%BA%B9%E5%9B%BE%E8%85%BE&mask_name=%E8%83%A1%E9%B8%9F%E9%9D%A2%E5%85%B7&neck_name=%E6%AF%9B%E7%BB%92%E9%A2%86%E5%AD%90&prop_name=%E8%8C%B6%E6%9D%AF&wing_name=%E9%B1%BC%E9%B3%9E%E5%8D%8A%E8%BE%B9%E6%96%97%E7%AF%B7&body-txt_name=true&face-txt_name=true&feet-txt_name=true&hair-txt_name=true&hat-txt_name=true&horn-txt_name=true&mask-txt_name=true&neck-txt_name=true&prop-txt_name=true&wing-txt_name=true
```

## 43. 十个部位全用紧凑标识 name_en_camel

```text
http://127.0.0.1:60704/img/render?body_name=CharSkyKidBodyClassicDress&face_name=CharSkyKidMaskElderRain&feet_name=CharSkyKidFeetAP20ShortStraps&hair_name=CharSkyKidHairAP11Messy01&hat_name=CharSkyKidHatAP27Constellation&horn_name=CharSkyKidHornAP25YellowPaint&mask_name=CharSkyKidMaskAP09Pigeon01&neck_name=CharSkyKidNeckAP12Scales01&prop_name=CharSkyKidPropTeaBath&wing_name=CharSkyKidWingAP13Shoulder01&body-txt_name=true&face-txt_name=true&feet-txt_name=true&hair-txt_name=true&hat-txt_name=true&horn-txt_name=true&mask-txt_name=true&neck-txt_name=true&prop-txt_name=true&wing-txt_name=true
```

## 44. 十个部位全用 internal_name

```text
http://127.0.0.1:60704/img/render?body_name=CharSkyKid_Body_ClassicDress&face_name=CharSkyKid_Mask_ElderRain&feet_name=CharSkyKid_Feet_AP20ShortStraps&hair_name=CharSkyKid_Hair_AP11Messy_01&hat_name=CharSkyKid_Hat_AP27Constellation&horn_name=CharSkyKid_Horn_AP25YellowPaint&mask_name=CharSkyKid_Mask_AP09Pigeon_01&neck_name=CharSkyKid_Neck_AP12Scales_01&prop_name=CharSkyKid_Prop_TeaBath&wing_name=CharSkyKid_Wing_AP13Shoulder_01&body-txt_name=true&face-txt_name=true&feet-txt_name=true&hair-txt_name=true&hat-txt_name=true&horn-txt_name=true&mask-txt_name=true&neck-txt_name=true&prop-txt_name=true&wing-txt_name=true
```

## 45. 四种匹配方式混合：ID + 中文名 + name_en_camel + internal_name

```text
http://127.0.0.1:60704/img/render?body_id=9501707&hair_name=%E5%87%8C%E4%B9%B1%E5%8D%B7%E5%8F%91&mask_name=CharSkyKidMaskAP09Pigeon01&wing_name=CharSkyKid_Wing_AP13Shoulder_01&body-txt_name=true&hair-txt_name=true&mask-txt_name=true&wing-txt_name=true
```

## 46. 小尺寸预览：混合传参并修改画布

```text
http://127.0.0.1:60704/img/render?bg_x=640&bg_y=360&title_txt=%E5%85%89%E5%B4%BD%E6%A1%A3%E6%A1%88&body_id=9501707&hair_name=%E5%87%8C%E4%B9%B1%E5%8D%B7%E5%8F%91&mask_name=CharSkyKid_Mask_AP09Pigeon_01&body-txt_name=true&hair-txt_name=true&mask-txt_name=true
```

## 47. 自定义标题和作者署名：使用 name_en_camel

```text
http://127.0.0.1:60704/img/render?title_txt=%E9%9D%92%E6%9F%A0%E5%85%89%E5%B4%BD%E6%A1%A3%E6%A1%88&author_name_2=Vincent&body_name=CharSkyKidBodyClassicDress&wing_name=CharSkyKidWingAP13Shoulder01&user-txt_name=true&body-txt_name=true&wing-txt_name=true
```

## 48. 自定义身高数值：使用 internal_name

```text
http://127.0.0.1:60704/img/render?currentHeight_txt=7.23456&scale_txt=0.12345&height_txt=1.23456&minHeight_txt=0.54321&maxHeight_txt=2.34567&hair_name=CharSkyKid_Hair_AP11Messy_01&prop_name=CharSkyKid_Prop_TeaBath&hair-txt_name=true&prop-txt_name=true
```

## 49. 调整图标位置和大小：中文名 + ID

```text
http://127.0.0.1:60704/img/render?hair_name=%E5%87%8C%E4%B9%B1%E5%8D%B7%E5%8F%91&hair_x=1300&hair_y=310&hair_w=190&hair_h=190&prop_name=92994870&prop_x=1500&prop_y=310&hair-txt_name=true&prop-txt_name=true
```

## 50. 自定义装扮背景框：name_en_camel + internal_name

```text
http://127.0.0.1:60704/img/render?mask_name=CharSkyKidMaskAP09Pigeon01&mask_bg_op=45&mask_bg_cr=35&mask_bg_w=190&mask_bg_h=190&wing_name=CharSkyKid_Wing_AP13Shoulder_01&wing_bg_square=true&wing_bg_op=40&mask-txt_name=true&wing-txt_name=true
```
