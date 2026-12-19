def process(body):
    if body == 'fail':
        raise ValueError('simulated permanent failure')


def handler(event, context):
    failures = []
    print(f"batch size={len(event['Records'])}")
    for record in event['Records']:
        message_id = record['messageId']
        receive_count = record['attributes']['ApproximateReceiveCount']
        try:
            process(record['body'])
        except ValueError:
            failures.append({'itemIdentifier': message_id})
            print(f'retry id={message_id} receive_count={receive_count}')
        else:
            print(f'ok id={message_id} receive_count={receive_count}')
    return {'batchItemFailures': failures}
