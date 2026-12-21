// Never copy request/response bodies, page content or call arguments into reports.
export default class SafeReporter {
  counts = {}
  onTestEnd(test, result) {
    this.counts[result.status] = (this.counts[result.status] || 0) + 1
    if (result.status !== 'passed') {
      const location = result.error?.location
      console.log(result.status, test.title, location?.file, location?.line)
      for (const error of result.errors) {
        const site = error.stack?.match(/\.spec\.js:\d+:\d+/g)
        if (site) console.log(site)
      }
    }
  }
  onError(error) {
    console.log(
      'Browser runner error',
      error.location?.file,
      error.location?.line,
    )
  }
  onEnd() {
    console.log(this.counts)
  }
}
