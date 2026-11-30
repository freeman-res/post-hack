import { Button, Result } from 'antd'
import { Link } from 'react-router-dom'

export default function ForbiddenPage() {
  return (
    <Result
      status="403"
      title="Нет доступа"
      subTitle="Этот раздел недоступен для вашей роли. Обратитесь к администратору, если доступ нужен."
      extra={<Link to="/"><Button type="primary">На главную</Button></Link>}
    />
  )
}
