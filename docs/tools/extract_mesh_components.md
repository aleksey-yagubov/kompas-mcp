# extract_mesh_components

Сохранить выбранные компоненты STL в отдельный STL с координатами в мм. Передайте hash, единицы и тот же допуск из mesh_components. transform — необязательная матрица 3×4 построчно [R00,R01,R02,tx,...], поворот и перенос в мм. Для предпросмотра результата используйте open_document и render_view.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "path": {
      "type": "string"
    },
    "units": {
      "type": "string",
      "enum": [
        "mm",
        "cm",
        "m"
      ]
    },
    "weld_tolerance_mm": {
      "type": "number",
      "exclusiveMinimum": 0
    },
    "source_sha256": {
      "type": "string"
    },
    "component_ids": {
      "type": "array",
      "items": {
        "type": "integer",
        "minimum": 0
      },
      "minItems": 1
    },
    "output_path": {
      "type": "string"
    },
    "transform": {
      "type": "array",
      "items": {
        "type": "number"
      },
      "minItems": 12,
      "maxItems": 12
    },
    "overwrite": {
      "type": "boolean"
    }
  },
  "required": [
    "path",
    "units",
    "source_sha256",
    "component_ids",
    "output_path"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
