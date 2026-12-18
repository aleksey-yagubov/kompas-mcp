# inspect

Объекты выбранного документа или параметры object_id. features — полное дерево; meshes — полигональные объекты, которые не входят в bodies. ID — строка КОМПАСа; для элемента эскиза задайте sketch_id. vertices возвращает вершины с point_mm. После изменений заново получите грани/рёбра/вершины.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "collection": {
      "type": "string",
      "enum": [
        "features",
        "bodies",
        "meshes",
        "faces",
        "edges",
        "vertices",
        "components",
        "selection"
      ]
    },
    "object_id": {
      "type": "string"
    },
    "sketch_id": {
      "type": "string"
    },
    "offset": {
      "type": "integer",
      "minimum": 0
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 200
    }
  },
  "required": [],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
