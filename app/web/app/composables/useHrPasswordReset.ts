export function useHrPasswordReset() {
  const auth = useAuth()

  function canResetEmployee(employeeId: number): boolean {
    return Boolean(
      auth.user.value
      && !auth.user.value.is_superuser
      && auth.hasPermission('user.update')
      && employeeId !== auth.user.value.employee_id
    )
  }

  return { canResetEmployee }
}
