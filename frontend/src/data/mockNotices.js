export const mockOffice = {
  name: 'Kaithangu MVD Demonstration Office',
}

const mockNotices = [
  {
    id: 'demo-public-notice',
    officeName: mockOffice.name,
    title: 'Sample public notice',
    description:
      'This fictional document is placeholder content to demonstrate how public notices will be presented on Kaithangu.',
    publicationDate: '2026-12-18T00:00:00+05:30',
    documentStatus: 'Published',
    pdfUrl: '/demo-notice.pdf',
    fileName: 'kaithangu-demo-notice.pdf',
  },
]

export function getMockNotices() {
  return Promise.resolve(mockNotices)
}
