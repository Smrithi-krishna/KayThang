\set ON_ERROR_STOP 1

BEGIN;

INSERT INTO auth.users (id, raw_app_meta_data)
VALUES
    ('11111111-1111-4111-8111-111111111111', '{"staff": true}'),
    ('22222222-2222-4222-8222-222222222222', '{"staff": true}'),
    ('33333333-3333-4333-8333-333333333333', '{"staff": false}')
ON CONFLICT (id) DO UPDATE
SET raw_app_meta_data = EXCLUDED.raw_app_meta_data;

INSERT INTO public.publications (
    id, title, office_name, original_filename, storage_path, file_size,
    sha256, status, uploaded_by, uploaded_at, reviewed_by, reviewed_at,
    published_by, published_at
)
VALUES
    (
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'Current notice', 'Test office',
        'current.pdf', 'current.pdf', 10, repeat('a', 64), 'published',
        '11111111-1111-4111-8111-111111111111', now(),
        '11111111-1111-4111-8111-111111111111', now(),
        '11111111-1111-4111-8111-111111111111', now()
    ),
    (
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 'Previous notice', 'Test office',
        'previous.pdf', 'previous.pdf', 10, repeat('b', 64), 'superseded',
        '11111111-1111-4111-8111-111111111111', now(),
        '11111111-1111-4111-8111-111111111111', now(),
        '11111111-1111-4111-8111-111111111111', now()
    ),
    (
        'dddddddd-dddd-4ddd-8ddd-dddddddddddd', 'Abandoned preview notice', 'Test office',
        'abandoned-preview.pdf', 'abandoned-preview.pdf', 10, repeat('e', 64), 'superseded',
        '11111111-1111-4111-8111-111111111111', now(),
        '11111111-1111-4111-8111-111111111111', now(),
        '11111111-1111-4111-8111-111111111111', now()
    )
ON CONFLICT (id) DO NOTHING;

-- Direct writes through the API-facing roles are denied.
SET LOCAL ROLE authenticated;
DO $$
BEGIN
    BEGIN
        UPDATE public.publications
        SET status = 'published'
        WHERE id = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
        RAISE EXCEPTION 'authenticated can directly write publications';
    EXCEPTION
        WHEN insufficient_privilege THEN NULL;
    END;
END
$$;
RESET ROLE;

DO $$
BEGIN
    IF has_table_privilege('anon', 'public.publications', 'INSERT,UPDATE,DELETE') THEN
        RAISE EXCEPTION 'anon has direct publication write privileges';
    END IF;
    IF has_table_privilege('authenticated', 'public.publications', 'INSERT,UPDATE,DELETE') THEN
        RAISE EXCEPTION 'authenticated has direct publication write privileges';
    END IF;
    IF has_table_privilege('anon', 'public.publication_restore_reviews', 'SELECT') THEN
        RAISE EXCEPTION 'anon can read restore reviews';
    END IF;
    IF has_table_privilege('authenticated', 'public.publication_restore_reviews', 'SELECT') THEN
        RAISE EXCEPTION 'authenticated can read restore reviews';
    END IF;
    IF has_function_privilege('anon', 'public.restore_publication(uuid,uuid)', 'EXECUTE') THEN
        RAISE EXCEPTION 'anon can execute restore_publication';
    END IF;
    IF has_function_privilege('authenticated', 'public.restore_publication(uuid,uuid)', 'EXECUTE') THEN
        RAISE EXCEPTION 'authenticated can execute restore_publication';
    END IF;
END
$$;

-- service_role must not bypass the workflow with direct table writes.
SET LOCAL ROLE service_role;
DO $$
BEGIN
    BEGIN
        INSERT INTO public.publications (
            id, title, office_name, original_filename, storage_path,
            file_size, sha256, uploaded_by
        ) VALUES (
            'cccccccc-cccc-4ccc-8ccc-cccccccccccc', 'Direct insert', 'Test office',
            'direct.pdf', 'direct.pdf', 10, repeat('d', 64),
            '11111111-1111-4111-8111-111111111111'
        );
        RAISE EXCEPTION 'service_role can directly INSERT publications';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
        UPDATE public.publications SET status = 'superseded'
        WHERE id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
        RAISE EXCEPTION 'service_role can directly UPDATE publications';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
        DELETE FROM public.publications
        WHERE id = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
        RAISE EXCEPTION 'service_role can directly DELETE publications';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
        TRUNCATE TABLE public.publications;
        RAISE EXCEPTION 'service_role can directly TRUNCATE publications';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;

    IF has_table_privilege(
        'service_role', 'public.publication_events', 'INSERT,UPDATE,DELETE,TRUNCATE'
    ) THEN
        RAISE EXCEPTION 'service_role has direct publication_events write privileges';
    END IF;
    IF has_table_privilege(
        'service_role', 'public.publication_restore_reviews', 'INSERT,UPDATE,DELETE,TRUNCATE'
    ) THEN
        RAISE EXCEPTION 'service_role has direct publication_restore_reviews write privileges';
    END IF;

    BEGIN
        INSERT INTO public.publication_events (
            id, publication_id, event_type, acted_by, occurred_at
        ) VALUES (
            9223372036854775000, 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            'restored', '11111111-1111-4111-8111-111111111111', now()
        );
        RAISE EXCEPTION 'service_role can directly INSERT publication_events';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
        INSERT INTO public.publication_restore_reviews (
            publication_id, publication_sha256, reviewed_by, reviewed_at,
            previewed_by, previewed_at
        ) VALUES (
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', repeat('b', 64),
            '11111111-1111-4111-8111-111111111111', now(),
            '11111111-1111-4111-8111-111111111111', now()
        );
        RAISE EXCEPTION 'service_role can directly INSERT publication_restore_reviews';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
END
$$;
RESET ROLE;

-- Legitimate staging, preview, review, and publication still work through functions.
SET LOCAL ROLE service_role;
SELECT * FROM public.stage_publication(
    'cccccccc-cccc-4ccc-8ccc-cccccccccccc', 'Staged notice', 'Test office',
    'staged.pdf', 'staged.pdf', 10, repeat('d', 64),
    '11111111-1111-4111-8111-111111111111'
);
SELECT * FROM public.record_publication_preview(
    'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
    '11111111-1111-4111-8111-111111111111'
);
SELECT * FROM public.review_publication(
    'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
    '11111111-1111-4111-8111-111111111111'
);
SELECT * FROM public.publish_publication(
    'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
    '11111111-1111-4111-8111-111111111111'
);
RESET ROLE;

DO $$
BEGIN
    IF (SELECT status FROM public.publications
        WHERE id = 'cccccccc-cccc-4ccc-8ccc-cccccccccccc') <> 'published' THEN
        RAISE EXCEPTION 'legitimate staged publication did not become published';
    END IF;
END
$$;

-- A superseded publication cannot be restored without a fresh restore review.
SET LOCAL ROLE service_role;
DO $$
DECLARE
    actual_message text;
BEGIN
    BEGIN
        PERFORM public.restore_publication(
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            '11111111-1111-4111-8111-111111111111'
        );
        RAISE EXCEPTION 'restore succeeded without restore review';
    EXCEPTION
        WHEN SQLSTATE '23514' THEN
            GET STACKED DIAGNOSTICS actual_message = MESSAGE_TEXT;
            IF actual_message <> 'A fresh restore preview is required before restoration' THEN
                RAISE EXCEPTION 'unexpected restore error: %', actual_message;
            END IF;
    END;
END
$$;
RESET ROLE;

DO $$
DECLARE
    current_status text;
    original_status text;
    previous_status text;
BEGIN
    SELECT status INTO current_status FROM public.publications
    WHERE id = 'cccccccc-cccc-4ccc-8ccc-cccccccccccc';
    SELECT status INTO original_status FROM public.publications
    WHERE id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
    SELECT status INTO previous_status FROM public.publications
    WHERE id = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
    IF current_status <> 'published'
       OR original_status <> 'superseded'
       OR previous_status <> 'superseded' THEN
        RAISE EXCEPTION 'failed restore changed the current publication';
    END IF;
END
$$;

-- Opening a preview without acknowledging it must not lock out another staff member.
SET LOCAL ROLE service_role;
SELECT * FROM public.preview_restore_publication(
    'dddddddd-dddd-4ddd-8ddd-dddddddddddd', repeat('e', 64),
    '11111111-1111-4111-8111-111111111111'
);
SELECT * FROM public.preview_restore_publication(
    'dddddddd-dddd-4ddd-8ddd-dddddddddddd', repeat('e', 64),
    '22222222-2222-4222-8222-222222222222'
);
RESET ROLE;

SET LOCAL ROLE service_role;
DO $$
DECLARE
    actual_message text;
BEGIN
    BEGIN
        PERFORM public.acknowledge_restore_publication(
            'dddddddd-dddd-4ddd-8ddd-dddddddddddd', repeat('e', 64),
            '11111111-1111-4111-8111-111111111111'
        );
        RAISE EXCEPTION 'cancelled preview staff member retained restore ownership';
    EXCEPTION WHEN SQLSTATE '23514' THEN
        GET STACKED DIAGNOSTICS actual_message = MESSAGE_TEXT;
        IF actual_message <> 'The restore review belongs to another staff member' THEN
            RAISE EXCEPTION 'unexpected cancelled preview acknowledgement error: %', actual_message;
        END IF;
    END;
END
$$;
SELECT * FROM public.acknowledge_restore_publication(
    'dddddddd-dddd-4ddd-8ddd-dddddddddddd', repeat('e', 64),
    '22222222-2222-4222-8222-222222222222'
);
DO $$
DECLARE
    actual_message text;
BEGIN
    BEGIN
        PERFORM public.restore_publication(
            'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
            '11111111-1111-4111-8111-111111111111'
        );
        RAISE EXCEPTION 'cancelled preview staff member restored the publication';
    EXCEPTION WHEN SQLSTATE '23514' THEN
        GET STACKED DIAGNOSTICS actual_message = MESSAGE_TEXT;
        IF actual_message <> 'The restore review belongs to another staff member' THEN
            RAISE EXCEPTION 'unexpected cancelled preview restore error: %', actual_message;
        END IF;
    END;
END
$$;
SELECT * FROM public.restore_publication(
    'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
    '22222222-2222-4222-8222-222222222222'
);
RESET ROLE;

DO $$
BEGIN
    IF (SELECT status FROM public.publications
        WHERE id = 'dddddddd-dddd-4ddd-8ddd-dddddddddddd') <> 'published'
       OR (SELECT status FROM public.publications
           WHERE id = 'cccccccc-cccc-4ccc-8ccc-cccccccccccc') <> 'superseded' THEN
        RAISE EXCEPTION 'replacement reviewer could not safely restore after cancellation';
    END IF;
END
$$;

-- A wrong PDF hash cannot create a restore acknowledgement.
SET LOCAL ROLE service_role;
DO $$
DECLARE
    actual_message text;
BEGIN
    BEGIN
        PERFORM public.preview_restore_publication(
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', repeat('c', 64),
            '11111111-1111-4111-8111-111111111111'
        );
        RAISE EXCEPTION 'restore review accepted a mismatched hash';
    EXCEPTION
        WHEN SQLSTATE '23514' THEN
            GET STACKED DIAGNOSTICS actual_message = MESSAGE_TEXT;
            IF actual_message <> 'The restore preview hash does not match the publication' THEN
                RAISE EXCEPTION 'unexpected restore preview error: %', actual_message;
            END IF;
    END;
END
$$;
RESET ROLE;

-- The correct hash records a fresh preview tied to the reviewing staff member and publication ID.
SET LOCAL ROLE service_role;
SELECT * FROM public.preview_restore_publication(
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', repeat('b', 64),
    '11111111-1111-4111-8111-111111111111'
);
SELECT * FROM public.acknowledge_restore_publication(
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', repeat('b', 64),
    '11111111-1111-4111-8111-111111111111'
);
RESET ROLE;

SET LOCAL ROLE service_role;
DO $$
DECLARE
    actual_message text;
BEGIN
    BEGIN
        PERFORM public.preview_restore_publication(
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            repeat('b', 64),
            '22222222-2222-4222-8222-222222222222'
        );
        RAISE EXCEPTION 'another staff member overwrote the restore review';
    EXCEPTION
        WHEN SQLSTATE '23514' THEN
            GET STACKED DIAGNOSTICS actual_message = MESSAGE_TEXT;
            IF actual_message <> 'The restore review belongs to another staff member' THEN
                RAISE EXCEPTION 'unexpected restore review error: %', actual_message;
            END IF;
    END;
END
$$;
RESET ROLE;

SET LOCAL ROLE service_role;
DO $$
DECLARE
    actual_message text;
BEGIN
    BEGIN
        PERFORM public.acknowledge_restore_publication(
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', repeat('b', 64),
            '22222222-2222-4222-8222-222222222222'
        );
        RAISE EXCEPTION 'another staff member acknowledged the restore review';
    EXCEPTION
        WHEN SQLSTATE '23514' THEN
            GET STACKED DIAGNOSTICS actual_message = MESSAGE_TEXT;
            IF actual_message <> 'The restore review belongs to another staff member' THEN
                RAISE EXCEPTION 'unexpected restore acknowledgement error: %', actual_message;
            END IF;
    END;
END
$$;
RESET ROLE;

SET LOCAL ROLE service_role;
DO $$
DECLARE
    actual_message text;
BEGIN
    BEGIN
        PERFORM public.restore_publication(
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            '22222222-2222-4222-8222-222222222222'
        );
        RAISE EXCEPTION 'restore accepted another staff member''s acknowledgement';
    EXCEPTION
        WHEN SQLSTATE '23514' THEN
            GET STACKED DIAGNOSTICS actual_message = MESSAGE_TEXT;
            IF actual_message <> 'The restore review belongs to another staff member' THEN
                RAISE EXCEPTION 'unexpected restore error: %', actual_message;
            END IF;
    END;
END
$$;
RESET ROLE;

-- Mutating the publication hash makes the stored restore review stale.
-- This is test fixture maintenance, so use the privileged PostgreSQL setup role.
RESET ROLE;
UPDATE public.publications
SET sha256 = repeat('c', 64)
WHERE id = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
SET LOCAL ROLE service_role;
DO $$
DECLARE
    actual_message text;
BEGIN
    BEGIN
        PERFORM public.restore_publication(
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            '11111111-1111-4111-8111-111111111111'
        );
        RAISE EXCEPTION 'restore accepted a stale PDF hash acknowledgement';
    EXCEPTION
        WHEN SQLSTATE '23514' THEN
            GET STACKED DIAGNOSTICS actual_message = MESSAGE_TEXT;
            IF actual_message <> 'The restore review is stale for this PDF' THEN
                RAISE EXCEPTION 'unexpected stale restore error: %', actual_message;
            END IF;
    END;
END
$$;
RESET ROLE;

DO $$
DECLARE
    current_status text;
    previous_status text;
BEGIN
    SELECT status INTO current_status FROM public.publications
    WHERE id = 'dddddddd-dddd-4ddd-8ddd-dddddddddddd';
    SELECT status INTO previous_status FROM public.publications
    WHERE id = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
    IF current_status <> 'published' OR previous_status <> 'superseded' THEN
        RAISE EXCEPTION 'failed restore safety check changed publication status';
    END IF;
END
$$;

-- A new review for the current hash permits the restore.
RESET ROLE;
UPDATE public.publications
SET sha256 = repeat('b', 64)
WHERE id = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
SET LOCAL ROLE service_role;
SELECT * FROM public.preview_restore_publication(
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', repeat('b', 64),
    '11111111-1111-4111-8111-111111111111'
);
SELECT * FROM public.acknowledge_restore_publication(
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', repeat('b', 64),
    '11111111-1111-4111-8111-111111111111'
);
SELECT * FROM public.restore_publication(
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
    '11111111-1111-4111-8111-111111111111'
);
RESET ROLE;

DO $$
BEGIN
    IF (SELECT status FROM public.publications
        WHERE id = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb') <> 'published'
       OR (SELECT status FROM public.publications
           WHERE id = 'dddddddd-dddd-4ddd-8ddd-dddddddddddd') <> 'superseded' THEN
        RAISE EXCEPTION 'freshly reviewed publication was not restored safely';
    END IF;
END
$$;

ROLLBACK;
