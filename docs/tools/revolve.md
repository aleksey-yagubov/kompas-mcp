# revolve

Вращение профиля вокруг axis_id; угол в градусах.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "sketch_id": {
      "type": "string"
    },
    "axis_id": {
      "type": "string"
    },
    "angle": {
      "type": "number",
      "exclusiveMinimum": 0,
      "maximum": 360
    },
    "name": {
      "type": "string"
    },
    "operation": {
      "type": "string",
      "enum": [
        "new",
        "union",
        "cut"
      ]
    },
    "reverse": {
      "type": "boolean"
    },
    "body_ids": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "minItems": 1
    }
  },
  "required": [
    "sketch_id",
    "axis_id",
    "angle",
    "name"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
