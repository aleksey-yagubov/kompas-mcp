# sketch_coordinates

Перевод между локальной системой эскиза и мировой. point содержит XYZ; при to_world используются XY.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "sketch_id": {
      "type": "string"
    },
    "point": {
      "type": "array",
      "items": {
        "type": "number"
      },
      "minItems": 3,
      "maxItems": 3
    },
    "to_world": {
      "type": "boolean"
    }
  },
  "required": [
    "sketch_id",
    "point"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
