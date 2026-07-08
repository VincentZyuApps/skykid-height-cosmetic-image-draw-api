# /img/render 本地请求示例

下面示例都请求本机默认服务地址 `http://127.0.0.1:60704/img/render`。

示例里的装扮 ID 和中文名均来自 `assets/cosmetic/json/cosmetic_data.json`，并且优先选用了本地 `assets/cosmetic/image-id` / `assets/cosmetic/image-txt` 中存在图片资源的项目。URL 中的中文参数已做 URL 编码。

## 1. 单个装扮 ID：身体=经典短裙

```text
http://127.0.0.1:60704/img/render?body_name=9501707&body-txt_name=true
```

## 2. 单个中文名：头发=凌乱卷发

```text
http://127.0.0.1:60704/img/render?hair_name=%E5%87%8C%E4%B9%B1%E5%8D%B7%E5%8F%91&hair-txt_name=true
```

## 3. 两个 ID：面部+脚部

```text
http://127.0.0.1:60704/img/render?face_name=252652358&feet_name=74506959&face-txt_name=true&feet-txt_name=true
```

## 4. 两个中文名：面具+脖饰

```text
http://127.0.0.1:60704/img/render?mask_name=%E8%83%A1%E9%B8%9F%E9%9D%A2%E5%85%B7&neck_name=%E6%AF%9B%E7%BB%92%E9%A2%86%E5%AD%90&mask-txt_name=true&neck-txt_name=true
```

## 5. ID 和中文名混合：身体 ID + 头发中文名

```text
http://127.0.0.1:60704/img/render?body_name=19011829&hair_name=%E7%BE%8A%E7%BB%92%E5%B8%BD&body-txt_name=true&hair-txt_name=true
```

## 6. 五件 ID 组合

```text
http://127.0.0.1:60704/img/render?body_name=36993010&hair_name=21382025&mask_name=377387846&wing_name=11666630&prop_name=15959877&body-txt_name=true&hair-txt_name=true&mask-txt_name=true&wing-txt_name=true&prop-txt_name=true
```

## 7. 五件中文名组合

```text
http://127.0.0.1:60704/img/render?body_name=%E5%9B%AD%E4%B8%81%E8%A3%A4%E5%AD%90&hair_name=%E5%81%8F%E5%88%86%E9%95%BF%E5%8F%91&mask_name=%E8%8A%B1%E9%92%BF%E9%9D%A2%E5%85%B7&wing_name=%E9%B1%BC%E9%B3%9E%E5%8D%8A%E8%BE%B9%E6%96%97%E7%AF%B7&prop_name=%E5%AE%B4%E4%BC%9A%E8%8A%82%E5%B0%8F%E5%86%B0%E6%A1%8C%E5%AD%90&body-txt_name=true&hair-txt_name=true&mask-txt_name=true&wing-txt_name=true&prop-txt_name=true
```

## 8. 十个部位全用 ID

```text
http://127.0.0.1:60704/img/render?body_name=9501707&face_name=367726874&feet_name=88286199&hair_name=8842536&hat_name=42895742&horn_name=240329801&mask_name=570479295&neck_name=148607714&prop_name=31683673&wing_name=68102609&body-txt_name=true&face-txt_name=true&feet-txt_name=true&hair-txt_name=true&hat-txt_name=true&horn-txt_name=true&mask-txt_name=true&neck-txt_name=true&prop-txt_name=true&wing-txt_name=true
```

## 9. 十个部位全用中文名

```text
http://127.0.0.1:60704/img/render?body_name=%E6%AD%A6%E5%A3%AB%E8%A3%A4&face_name=%E5%8D%95%E7%89%87%E7%9C%BC%E9%95%9C&feet_name=%E9%BB%91%E7%9A%AE%E9%9E%8B&hair_name=%E7%BE%8A%E7%BB%92%E5%B8%BD&hat_name=%E6%9D%BE%E6%9E%9C%E5%8F%91%E9%A5%B0&horn_name=%E9%BB%84%E8%89%B2%E7%9F%AD%E7%BA%B9%E5%9B%BE%E8%85%BE&mask_name=%E6%89%81%E5%98%B4%E9%9B%80%E9%9D%A2&neck_name=%E5%9C%A3%E8%AF%9E%E9%A2%86%E7%BB%93&prop_name=%E5%8F%B0%E5%BC%8F%E9%92%A2%E7%90%B4&wing_name=%E6%B0%B4%E6%B3%A2%E6%96%97%E7%AF%B7&body-txt_name=true&face-txt_name=true&feet-txt_name=true&hair-txt_name=true&hat-txt_name=true&horn-txt_name=true&mask-txt_name=true&neck-txt_name=true&prop-txt_name=true&wing-txt_name=true
```

## 10. 自定义画布和基础身高数值

```text
http://127.0.0.1:60704/img/render?bg_x=1280&bg_y=720&currentHeight_txt=7.23456&scale_txt=0.12345&height_txt=1.23456&minHeight_txt=0.54321&maxHeight_txt=2.34567&body_name=9501707&body-txt_name=true
```

## 11. 自定义标题和用户名

```text
http://127.0.0.1:60704/img/render?title_txt=%E9%9D%92%E6%9F%A0%E5%85%89%E5%B4%BD%E6%A1%A3%E6%A1%88&user_name=Vincent&body_name=9501707&hair_name=%E5%87%8C%E4%B9%B1%E5%8D%B7%E5%8F%91&body-txt_name=true&hair-txt_name=true
```

## 12. 自定义指标标签文字

```text
http://127.0.0.1:60704/img/render?current-txt_txt=%E7%8E%B0%E5%9C%A8%E8%BA%AB%E9%AB%98&scale-txt_txt=%E4%BD%93%E5%9E%8B%E5%80%BC&height-txt_txt=H%E5%80%BC&minHeight-txt_txt=%E6%9C%80%E4%BD%8E&maxHeight-txt_txt=%E6%9C%80%E9%AB%98&currentHeight_txt=7.00000&scale_txt=0.00000&height_txt=1.00000
```

## 13. 自定义颜色和模糊强度

```text
http://127.0.0.1:60704/img/render?gm=20&title_color=%28255%2C220%2C120%29&currentHeight_color=%28254%2C216%2C76%29&body_name=19011829&body-txt_name=true
```

## 14. 自定义面板位置和透明度

```text
http://127.0.0.1:60704/img/render?x=100&y=80&w=1500&h=850&cr=48&op=35&wing_name=11666630&wing-txt_name=true
```

## 15. 指定真实背景文件

```text
http://127.0.0.1:60704/img/render?bg=010b149487a8c85b0da4cdf094ffa8a6.webp&bg_x=1920&bg_y=1080&hair_name=8842536&hair-txt_name=true
```

## 16. 指定中文 logo 文件

```text
http://127.0.0.1:60704/img/render?logo=selected%2FLOGO.%E5%85%89%E9%81%87.png&logo_w=140&logo_h=140&body_name=9501707&body-txt_name=true
```

## 17. 指定底部 selected 中文文件

```text
http://127.0.0.1:60704/img/render?lastimage1=LOGO.%E5%85%89%E9%81%87.png&lastimage2=SLOGEN.%E5%85%89%E6%98%AF%E9%81%87%E8%A7%81%EF%BC%8C%E5%B0%B1%E5%BE%88%E7%BE%8E%E5%A5%BD.png&body_name=9501707&body-txt_name=true
```

## 18. 调整头发图标位置和大小

```text
http://127.0.0.1:60704/img/render?hair_name=%E5%87%8C%E4%B9%B1%E5%8D%B7%E5%8F%91&hair_x=1300&hair_y=310&hair_w=190&hair_h=190&hair-txt_name=true
```

## 19. 调整装扮背景框

```text
http://127.0.0.1:60704/img/render?mask_name=%E8%83%A1%E9%B8%9F%E9%9D%A2%E5%85%B7&mask_bg_op=45&mask_bg_cr=35&mask_bg_w=190&mask_bg_h=190&mask-txt_name=true
```

## 20. 方形装扮背景框

```text
http://127.0.0.1:60704/img/render?prop_name=%E5%8F%B0%E5%BC%8F%E9%92%A2%E7%90%B4&prop_bg_square=true&prop_bg_op=40&prop-txt_name=true
```

## 21. 装扮排序 mumber

```text
http://127.0.0.1:60704/img/render?wing_name=68102609&body_name=9501707&hair_name=8842536&wing_mumber=1&body_mumber=2&hair_mumber=3&wing-txt_name=true&body-txt_name=true&hair-txt_name=true
```

## 22. 自定义装扮分类标签

```text
http://127.0.0.1:60704/img/render?body_name=9501707&body-txt_txt=%E8%A1%A3%E6%9C%8D&body-txt_name=true&hair_name=%E5%87%8C%E4%B9%B1%E5%8D%B7%E5%8F%91&hair-txt_txt=%E5%8F%91%E5%9E%8B&hair-txt_name=true
```

## 23. 自定义时间戳格式和位置

```text
http://127.0.0.1:60704/img/render?ts_format=%25Y-%25m-%25d+%25H%3A%25M%3A%25S&ts_x=1350&ts_y=930&body_name=9501707&body-txt_name=true
```

## 24. 自定义分割线

```text
http://127.0.0.1:60704/img/render?line_min=2&line_max=8&line_x=520&line_y=750&line_height=120&lastimage1=LOGO.%E5%85%89%E9%81%87.png&lastimage2=SLOGEN.%E5%85%89%E6%98%AF%E9%81%87%E8%A7%81%EF%BC%8C%E5%B0%B1%E5%BE%88%E7%BE%8E%E5%A5%BD.png
```

## 25. 小尺寸预览组合

```text
http://127.0.0.1:60704/img/render?bg_x=640&bg_y=360&title_txt=%E5%85%89%E5%B4%BD%E6%A1%A3%E6%A1%88&body_name=9501707&hair_name=%E5%87%8C%E4%B9%B1%E5%8D%B7%E5%8F%91&mask_name=%E8%83%A1%E9%B8%9F%E9%9D%A2%E5%85%B7&body-txt_name=true&hair-txt_name=true&mask-txt_name=true
```
