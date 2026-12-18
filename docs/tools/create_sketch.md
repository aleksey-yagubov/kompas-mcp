# create_sketch

Создать именованный эскиз. plane — координатная плоскость, face_id — альтернативная опора; offset в мм.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "name": {
      "type": "string"
    },
    "plane": {
      "type": "string",
      "enum": [
        "XOY",
        "XOZ",
        "YOZ"
      ]
    },
    "offset": {
      "type": "number"
    },
    "face_id": {
      "type": "string"
    }
  },
  "required": [
    "name"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
