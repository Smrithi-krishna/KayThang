export function isAuthorizedStaff(user) {
  return user?.app_metadata?.staff === true
}

export class StaffAccessError extends Error {
  constructor(message = 'This account is not authorized for staff access.') {
    super(message)
    this.name = 'StaffAccessError'
  }
}
