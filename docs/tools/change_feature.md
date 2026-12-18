# change_feature

Изменить имя, подавление, удалить операцию или настроить выдавливание: end_type, depth, depth_object_id, direction, second как у extrude. Неуказанные параметры сохраняются; при смене режима задайте необходимые глубину/опору. После Update возвращает фактические режимы.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "object_id": {
      "type": "string"
    },
    "name": {
      "type": "string"
    },
    "excluded": {
      "type": "boolean"
    },
    "delete": {
      "type": "boolean"
    },
    "end_type": {
      "type": "string",
      "enum": [
        "blind",
        "through_all",
        "nearest_surface",
        "up_to_vertex",
        "beyond_vertex",
        "up_to_surface",
        "beyond_surface"
      ]
    },
    "depth": {
      "type": "number",
      "minimum": 0,
      "description": "мм: глубина >0 для blind; отступ >=0 до/за объектом. Для through_all/nearest_surface не задавать."
    },
    "depth_object_id": {
      "type": "string"
    },
    "direction": {
      "type": "string",
      "enum": [
        "normal",
        "reverse",
        "both",
        "mid_plane"
      ]
    },
    "second": {
      "type": "object",
      "properties": {
        "end_type": {
          "type": "string",
          "enum": [
            "blind",
            "through_all",
            "nearest_surface",
            "up_to_vertex",
            "beyond_vertex",
            "up_to_surface",
            "beyond_surface"
          ]
        },
        "depth": {
          "type": "number",
          "minimum": 0,
          "description": "мм: глубина >0 для blind; отступ >=0 до/за объектом. Для through_all/nearest_surface не задавать."
        },
        "depth_object_id": {
          "type": "string"
        }
      },
      "additionalProperties": false
    }
  },
  "required": [
    "object_id"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
