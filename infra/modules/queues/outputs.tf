output "queues" {
  value = {
    for key, queue in aws_sqs_queue.this : key => {
      name     = queue.name
      url      = queue.url
      arn      = queue.arn
      dlq_name = aws_sqs_queue.dlq[key].name
      dlq_arn  = aws_sqs_queue.dlq[key].arn
    }
  }
}
