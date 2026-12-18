# camera

Прочитать/изменить камеру. По умолчанию current. direction — направление взгляда, up — верх; normal_to — плоскость/плоская грань. Новый вид остаётся в UI.

## Аргументы

```json
{
  "type": "object",
  "properties": {
    "view": {
      "type": "string",
      "enum": [
        "current",
        "iso",
        "front",
        "back",
        "top",
        "bottom",
        "left",
        "right"
      ]
    },
    "normal_to": {
      "type": "string"
    },
    "direction": {
      "type": "array",
      "items": {
        "type": "number"
      },
      "minItems": 3,
      "maxItems": 3
    },
    "up": {
      "type": "array",
      "items": {
        "type": "number"
      },
      "minItems": 3,
      "maxItems": 3
    },
    "fit": {
      "type": "boolean",
      "description": "Вписать весь документ. fit=true несовместим с scale и fit_objects."
    },
    "scale": {
      "type": "number",
      "exclusiveMinimum": 0,
      "description": "Явный масштаб; несовместим с fit=true и fit_objects."
    },
    "perspective": {
      "type": "boolean"
    },
    "fit_objects": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "minItems": 1,
      "description": "Вписать указанные объекты; несовместим с fit=true и scale."
    }
  },
  "required": [],
  "additionalProperties": false
}
```

## Использование и проверки

Выбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.

В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.
