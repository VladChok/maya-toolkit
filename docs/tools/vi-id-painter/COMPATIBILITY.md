# Совместимость VI ID Painter V1.0

Принято FRIDAY 28 ноября 2026 года со статусом `V1.0_ACCEPTED_WITH_LIMITS`. Принятое ядро — `e14c2aa984ea63353ee55f6e7e0d96b1764ac7f1`. [PR #40](https://github.com/VladChok/maya-toolkit/pull/40)

| Компонент | Проверенная конфигурация | Результат |
| --- | --- | --- |
| ОС | Windows | Изолированные профили и локальная папка моста |
| Maya | 2026.3, Python 3.11.9, NumPy 1.26.4 | Paint ID, Bake, UI CLEAR, установка и откат |
| CLEAR | `clear-smart-mirror-p021-6175198c410c` | Favorites, поиск и панель VI ID Painter |
| Substance 3D Painter | 11.1.1, встроенные Python API 0.3.5 и Python 3.11.6 | Send, редактируемый Color Selection, Update, откат синхронизации и повторный Send |
| Substance 3D Painter | 12.1.2 | `NOT_TESTED` |
| Строгий первый экспорт Base Color после Reopen | 11.1.1 | `FAIL`, подтверждённое ограничение пересчёта Painter |

Поддерживаются один UV-тайл 1001, `map1`, один материал на отправку и локальные меши Maya без instances и references. Положительные UV-пересечения между разными ID блокируют Bake. Сложенные шеллы с одинаковыми ID поддерживаются. Проверяйте предупреждения о subpixel faces при выбранном разрешении. UDIM и Quick Paint находятся вне V1.0.

На синтетике и копии Clown пользовательские мазки совпали побитово после Update. При Reopen их координаты сохранились. Первый полный экспорт Base Color после Reopen на Clown отличался в 2 442 текселях на величину до 1 из 255 по каналу. После пересчёта осталось два отличия относительно исходного экспорта перед Save. Отдельный цикл Save → Reopen без моста подтвердил, что переключение видимости **Artist Mask Paint** с возвратом в исходное состояние восстанавливает контрольную композицию в RGB8 и RGB16. Это ограничение Painter при работе с итоговым Base Color. Запекание ID Map проверено на точные RGB. [Отчёт и измерения](https://drive.google.com/drive/folders/125CgRHYgA4UPkLo2SGpNHsGj1laPtZkF)
