# set_visibility

Изменить/прочитать видимость. Пообъектный результат — по IsHidden; native_return отдельно. Флаги true показывают категорию, false скрывают. MCP вызывает только setter указанных категорий. В Linux v25 чтение designations может повторять dimensions; отказ обратного чтения возвращается в checks. Без аргументов читает общие флаги.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "object_ids": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "minItems": 1
    },
    "visible": {
      "type": "boolean"
    },
    "planes": {
      "type": "boolean"
    },
    "axes": {
      "type": "boolean"
    },
    "sketches": {
      "type": "boolean"
    },
    "origins": {
      "type": "boolean"
    },
    "surfaces": {
      "type": "boolean"
    },
    "curves": {
      "type": "boolean"
    },
    "control_points": {
      "type": "boolean"
    },
    "dimensions": {
      "type": "boolean"
    },
    "designations": {
      "type": "boolean"
    },
    "threads": {
      "type": "boolean"
    }
  },
  "required": [],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
