import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { LoginPage } from './LoginPage'

describe('registration handoff', () => {
  it('offers registration when opened directly', () => {
    render(<LoginPage />)
    expect(
      screen.getByRole('link', { name: 'Create an account' }),
    ).toHaveAttribute('href', '/register')
  })
  it('renders a real link when an approved registration destination is supplied', () => {
    render(<LoginPage registrationHref="/register" />)
    expect(
      screen.getByRole('link', { name: 'Create an account' }),
    ).toHaveAttribute('href', '/register')
  })
})
