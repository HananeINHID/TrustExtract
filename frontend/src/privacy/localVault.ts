const DB_NAME = "trustextract-vault";

export async function saveCorrespondenceTable(_documentId: string, _table: Record<string, string>): Promise<void> {
  void DB_NAME;
  throw new Error("IndexedDB vault is not implemented yet. Correspondence tables must remain on-device.");
}
