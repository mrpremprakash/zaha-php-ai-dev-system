CREATE TRIGGER prevent_approved_document_update
BEFORE UPDATE ON documents
FOR EACH ROW
WHEN OLD.status = 'APPROVED'
BEGIN
    SELECT RAISE(
        ABORT,
        'Approved documents are immutable'
    );
END;

CREATE TRIGGER prevent_approved_document_delete
BEFORE DELETE ON documents
FOR EACH ROW
WHEN OLD.status = 'APPROVED'
BEGIN
    SELECT RAISE(
        ABORT,
        'Approved documents cannot be deleted'
    );
END;

PRAGMA user_version = 2;
