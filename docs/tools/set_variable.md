# set_variable

Изменить переменную: value, expression (формула КОМПАСа с заранее созданными переменными) или link — взаимно исключающие. create=true создаёт пользовательскую переменную детали/сборки. external=true/false делает её внешней/внутренней; external и note можно менять без значения. object_id задаёт операцию/вставку, имена брать из list_variables. ok — проверка записи; rebuild_ok и diagnostics — отдельное состояние модели.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "name": {
      "type": "string"
    },
    "object_id": {
      "type": "string"
    },
    "value": {
      "type": "number"
    },
    "expression": {
      "type": "string"
    },
    "create": {
      "type": "boolean"
    },
    "note": {
      "type": "string"
    },
    "external": {
      "type": "boolean"
    },
    "link": {
      "type": "object",
      "properties": {
        "document": {
          "type": "string"
        },
        "variable": {
          "type": "string"
        }
      },
      "required": [
        "document",
        "variable"
      ],
      "additionalProperties": false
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
