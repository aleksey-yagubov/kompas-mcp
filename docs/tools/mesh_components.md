# mesh_components

Связные компоненты готового STL-файла, габариты в мм, число треугольников и кратность рёбер. Явно задайте единицы исходных координат. Вершины объединяются по округлению на сетку допуска (по умолчанию 1e-6 мм). Это не полная проверка сетки. Для объекта в КОМПАСе сначала сохраните STL через GUI с нужными параметрами экспорта.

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
    "offset": {
      "type": "integer",
      "minimum": 0
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 1000
    }
  },
  "required": [
    "path",
    "units"
  ],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
