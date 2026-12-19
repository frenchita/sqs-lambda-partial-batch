# SQS con Lambda: respuestas parciales de lote

Una cola estándar, un consumidor en Python y una DLQ desplegados con AWS SAM. La prueba local verifica un lote mixto y la prueba en AWS muestra cómo se reintenta un mensaje fallido hasta que SQS lo mueve a la DLQ.

## Requisitos

- Bash en Linux, macOS o WSL. En Windows, usá WSL para todos los comandos.
- Git, AWS CLI v2, AWS SAM CLI y Python 3. No hay dependencias de Python ni se necesita Docker. La plantilla usa Python 3.13 como runtime de Lambda.
- Una cuenta de pruebas con una sesión válida de AWS. Tu identidad debe poder desplegar y borrar el stack de CloudFormation, administrar sus recursos de Lambda, SQS, IAM y CloudWatch Logs, usar el bucket de artefactos de SAM y hacer las operaciones de prueba en SQS y Logs. Si el bucket administrado no existe, SAM necesita permisos para crear su stack y bucket.

## Instalación y configuración

1. Cloná el repositorio y entrá a la carpeta:

```bash
git clone https://github.com/frenchita/sqs-lambda-partial-batch.git
cd sqs-lambda-partial-batch
```

2. Prepará tu copia local de la configuración:

```bash
cp .env.example .env
```

   - `AWS_DEFAULT_REGION`: región de AWS habilitada en tu cuenta. `us-east-1` es el valor de ejemplo. Si la terminal ya tiene `AWS_REGION` definida, quitála o asegurate de que coincida para que las herramientas apunten a la misma región.
   - `STACK_NAME`: nombre nuevo para este stack en esa cuenta y región. Conservá el nombre de ejemplo si está libre.

   No agregues credenciales al archivo. Usá tu perfil habitual de AWS CLI e iniciá sesión si corresponde. Cargá la configuración y verificá la identidad:

```bash
. ./.env
aws sts get-caller-identity
```

3. Probá el handler. La salida termina con `OK`; el test comprueba que los dos mensajes válidos se procesen y que sólo se devuelva el ID del fallido.

```bash
python3 -m unittest -v test_partial
```

## Desplegar y ejecutar

En la misma terminal, validá la plantilla:

```bash
sam validate --template-file template.yaml --region "$AWS_DEFAULT_REGION"
```

Desplegá los recursos en la cuenta de pruebas. `--resolve-s3` usa el bucket administrado de SAM y `CAPABILITY_IAM` autoriza la creación del rol de ejecución.

```bash
sam deploy --template-file template.yaml --stack-name "$STACK_NAME" --region "$AWS_DEFAULT_REGION" --resolve-s3 --capabilities CAPABILITY_IAM --no-confirm-changeset --no-fail-on-empty-changeset
```

Enviá el lote de ejemplo una sola vez y verificá que el resultado tenga tres entradas en `Successful` y ninguna en `Failed`.

```bash
QUEUE_URL=$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" --query "Stacks[0].Outputs[?OutputKey=='WorkQueueUrl'].OutputValue | [0]" --output text)
aws sqs send-message-batch --queue-url "$QUEUE_URL" --entries file://messages.json
```

## Comprobar el resultado

```bash
LOG_GROUP=$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" --query "Stacks[0].Outputs[?OutputKey=='ConsumerLogGroup'].OutputValue | [0]" --output text)
aws logs tail "$LOG_GROUP" --since 10m --follow
```

Buscá dos IDs con `ok` y el mismo ID fallido en líneas `retry` con un contador de recepciones que aumenta. Este es un extracto posible, sin marcas de tiempo y con los IDs abreviados. SQS estándar no garantiza el orden ni que los tres mensajes entren en el mismo lote.

```text
batch size=3
ok id=ID_A receive_count=1
retry id=ID_FALLIDO receive_count=1
ok id=ID_B receive_count=1
batch size=1
retry id=ID_FALLIDO receive_count=2
```

Salí con Ctrl+C y consultá la DLQ, no la cola de trabajo. Si todavía obtenés `null`, esperá unos minutos desde el envío y repetí la consulta. La lectura no elimina el mensaje.

```bash
DLQ_URL=$(aws cloudformation describe-stacks --stack-name "$STACK_NAME" --query "Stacks[0].Outputs[?OutputKey=='DeadLetterQueueUrl'].OutputValue | [0]" --output text)
aws sqs receive-message --queue-url "$DLQ_URL" --wait-time-seconds 20 --visibility-timeout 0 --query 'Messages[].Body' --output json
```

Salida esperada:

```text
[
    "fail"
]
```

## Estructura del proyecto

```text
.
├── .env.example     # Región y nombre de stack de ejemplo, sin credenciales.
├── .gitignore       # Excluye configuración local y archivos generados.
├── messages.json    # Dos mensajes válidos y uno que falla siempre.
├── src/
│   └── app.py       # Handler y respuesta parcial de lote.
├── template.yaml    # Función, colas, logs y origen de eventos.
└── test_partial.py  # Prueba local y determinista de un lote mixto.
```

## Limpieza

Borrá el stack de la demo, incluidas las colas y su contenido. No borres manualmente el bucket administrado de SAM: puede ser compartido.

```bash
sam delete --stack-name "$STACK_NAME" --region "$AWS_DEFAULT_REGION" --no-prompts
```

## Solución de problemas

- `Unable to locate credentials`: cargá un perfil válido, renová la sesión si hace falta y repetí el chequeo de identidad antes de seguir.
- `sam: command not found`: instalá AWS SAM CLI y abrí una terminal con el ejecutable en el PATH; AWS CLI por sí sola no instala SAM.
- `The provided execution role does not have permissions to call ReceiveMessage on SQS`: si reemplazaste el rol de SAM, revisá que el rol de Lambda tenga `sqs:ReceiveMessage`, `sqs:DeleteMessage` y `sqs:GetQueueAttributes` sobre la cola de origen.
- `Queue visibility timeout: 2 seconds is less than Function timeout: 5 seconds`: si editaste esos valores, subí la visibilidad de la cola de origen. Tomá como referencia seis veces el timeout de la función más la ventana de agrupación.

## Licencia

Dominio público ([The Unlicense](https://unlicense.org)). Podés usar, copiar, modificar, distribuir y vender este código, para lo que quieras, sin pedir permiso y sin nombrar al autor. Ver [LICENSE](LICENSE).

---

📖 Tutorial completo: https://danielsegovia.com/tutoriales/procesar-mensajes-sqs-lambda/
