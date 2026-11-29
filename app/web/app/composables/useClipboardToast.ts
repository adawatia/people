export function useClipboardToast() {
  const toast = useToast()

  async function copyText(text: string | number, successTitle: string, failureTitle = 'Could not copy to clipboard') {
    const value = String(text)
    if (!import.meta.client || !navigator.clipboard?.writeText) {
      toast.add({ title: failureTitle, color: 'warning' })
      return false
    }
    try {
      await navigator.clipboard.writeText(value)
      toast.add({ title: successTitle, color: 'success' })
      return true
    } catch {
      toast.add({ title: failureTitle, color: 'warning' })
      return false
    }
  }

  return { copyText }
}
