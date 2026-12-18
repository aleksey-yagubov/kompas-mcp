# set_material

Задать название материала и плотность в кг/м³ с проверкой чтением. Это не выбор из справочника материалов. Без object_id — корневая деталь.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "material": {
      "type": "string"
    },
    "density_kg_m3": {
      "type": "number",
      "exclusiveMinimum": 0
    },
    "object_id": {
      "type": "string"
    }
  },
  "required": [
    "material",
    "density_kg_m3"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
