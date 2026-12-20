ALTER TABLE public.publication_restore_reviews
    ALTER COLUMN reviewed_by DROP NOT NULL,
    ALTER COLUMN reviewed_at DROP NOT NULL,
    ADD COLUMN IF NOT EXISTS previewed_by uuid REFERENCES auth.users(id),
    ADD COLUMN IF NOT EXISTS previewed_at timestamptz;

DELETE FROM public.publication_restore_reviews;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.publication_restore_reviews'::regclass
          AND conname = 'publication_restore_reviews_preview_pair'
    ) THEN
        ALTER TABLE public.publication_restore_reviews
            ADD CONSTRAINT publication_restore_reviews_preview_pair CHECK (
                (previewed_by IS NULL AND previewed_at IS NULL)
                OR (previewed_by IS NOT NULL AND previewed_at IS NOT NULL)
            );
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'public.publication_restore_reviews'::regclass
          AND conname = 'publication_restore_reviews_ack_pair'
    ) THEN
        ALTER TABLE public.publication_restore_reviews
            ADD CONSTRAINT publication_restore_reviews_ack_pair CHECK (
                (reviewed_by IS NULL AND reviewed_at IS NULL)
                OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)
            );
    END IF;
END
$$;

DROP FUNCTION IF EXISTS public.review_restore_publication(uuid, text, uuid);

CREATE OR REPLACE FUNCTION public.preview_restore_publication(
    p_publication_id uuid,
    p_publication_sha256 text,
    p_staff_id uuid
)
RETURNS public.publication_restore_reviews
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, auth
AS $$
DECLARE
    selected_publication public.publications;
    restore_review public.publication_restore_reviews;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM auth.users
        WHERE id = p_staff_id
          AND raw_app_meta_data ->> 'staff' = 'true'
    ) THEN
        RAISE EXCEPTION 'Restore preview requires authorised staff' USING ERRCODE = '42501';
    END IF;

    SELECT * INTO selected_publication
    FROM public.publications
    WHERE id = p_publication_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Publication for restore preview was not found' USING ERRCODE = 'P0002';
    END IF;
    IF selected_publication.status <> 'superseded' THEN
        RAISE EXCEPTION 'Only a superseded publication can receive a restore preview' USING ERRCODE = '23514';
    END IF;
    IF selected_publication.sha256 <> p_publication_sha256 THEN
        RAISE EXCEPTION 'The restore preview hash does not match the publication' USING ERRCODE = '23514';
    END IF;

    SELECT * INTO restore_review
    FROM public.publication_restore_reviews
    WHERE publication_id = p_publication_id
    FOR UPDATE;

    IF FOUND AND (
        restore_review.previewed_by IS DISTINCT FROM p_staff_id
        OR (
            restore_review.reviewed_by IS NOT NULL
            AND restore_review.reviewed_by IS DISTINCT FROM p_staff_id
        )
    ) THEN
        RAISE EXCEPTION 'The restore review belongs to another staff member' USING ERRCODE = '23514';
    END IF;

    INSERT INTO public.publication_restore_reviews (
        publication_id, publication_sha256, reviewed_by, reviewed_at,
        previewed_by, previewed_at
    )
    VALUES (
        p_publication_id, p_publication_sha256, NULL, NULL,
        p_staff_id, now()
    )
    ON CONFLICT (publication_id) DO UPDATE
    SET publication_sha256 = EXCLUDED.publication_sha256,
        reviewed_by = NULL,
        reviewed_at = NULL,
        previewed_by = EXCLUDED.previewed_by,
        previewed_at = EXCLUDED.previewed_at
    RETURNING * INTO restore_review;

    RETURN restore_review;
END;
$$;

CREATE OR REPLACE FUNCTION public.acknowledge_restore_publication(
    p_publication_id uuid,
    p_publication_sha256 text,
    p_staff_id uuid
)
RETURNS public.publication_restore_reviews
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, auth
AS $$
DECLARE
    selected_publication public.publications;
    restore_review public.publication_restore_reviews;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM auth.users
        WHERE id = p_staff_id
          AND raw_app_meta_data ->> 'staff' = 'true'
    ) THEN
        RAISE EXCEPTION 'Restore acknowledgement requires authorised staff' USING ERRCODE = '42501';
    END IF;

    SELECT * INTO selected_publication
    FROM public.publications
    WHERE id = p_publication_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Publication for restore acknowledgement was not found' USING ERRCODE = 'P0002';
    END IF;
    IF selected_publication.status <> 'superseded' THEN
        RAISE EXCEPTION 'Only a superseded publication can receive a restore acknowledgement' USING ERRCODE = '23514';
    END IF;
    IF selected_publication.sha256 <> p_publication_sha256 THEN
        RAISE EXCEPTION 'The restore acknowledgement hash does not match the publication' USING ERRCODE = '23514';
    END IF;

    SELECT * INTO restore_review
    FROM public.publication_restore_reviews
    WHERE publication_id = p_publication_id
    FOR UPDATE;

    IF NOT FOUND OR restore_review.previewed_at IS NULL THEN
        RAISE EXCEPTION 'A fresh restore preview is required before acknowledgement' USING ERRCODE = '23514';
    END IF;
    IF restore_review.previewed_by IS DISTINCT FROM p_staff_id
       OR (
           restore_review.reviewed_by IS NOT NULL
           AND restore_review.reviewed_by IS DISTINCT FROM p_staff_id
       ) THEN
        RAISE EXCEPTION 'The restore review belongs to another staff member' USING ERRCODE = '23514';
    END IF;

    UPDATE public.publication_restore_reviews
    SET reviewed_by = p_staff_id,
        reviewed_at = now()
    WHERE publication_id = p_publication_id
    RETURNING * INTO restore_review;
    RETURN restore_review;
END;
$$;

CREATE OR REPLACE FUNCTION public.restore_publication(
    p_publication_id uuid,
    p_staff_id uuid
)
RETURNS public.publications
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, auth
AS $$
DECLARE
    selected_publication public.publications;
    restore_review public.publication_restore_reviews;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM auth.users
        WHERE id = p_staff_id
          AND raw_app_meta_data ->> 'staff' = 'true'
    ) THEN
        RAISE EXCEPTION 'Restore requires authorised staff' USING ERRCODE = '42501';
    END IF;

    PERFORM pg_advisory_xact_lock(hashtext('kaithangu-publication-publish'), 1);

    SELECT * INTO selected_publication
    FROM public.publications
    WHERE id = p_publication_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Publication for restore was not found' USING ERRCODE = 'P0002';
    END IF;
    IF selected_publication.status = 'published' THEN
        RETURN selected_publication;
    END IF;
    IF selected_publication.status <> 'superseded' THEN
        RAISE EXCEPTION 'Only a superseded publication can be restored' USING ERRCODE = '23514';
    END IF;

    SELECT * INTO restore_review
    FROM public.publication_restore_reviews
    WHERE publication_id = p_publication_id
    FOR UPDATE;

    IF NOT FOUND OR restore_review.previewed_at IS NULL THEN
        RAISE EXCEPTION 'A fresh restore preview is required before restoration' USING ERRCODE = '23514';
    END IF;
    IF restore_review.reviewed_at IS NULL THEN
        RAISE EXCEPTION 'An explicit restore acknowledgement is required before restoration' USING ERRCODE = '23514';
    END IF;
    IF restore_review.publication_sha256 <> selected_publication.sha256 THEN
        RAISE EXCEPTION 'The restore review is stale for this PDF' USING ERRCODE = '23514';
    END IF;
    IF restore_review.previewed_by IS DISTINCT FROM p_staff_id
       OR restore_review.reviewed_by IS DISTINCT FROM p_staff_id THEN
        RAISE EXCEPTION 'The restore review belongs to another staff member' USING ERRCODE = '23514';
    END IF;

    UPDATE public.publications SET status = 'superseded' WHERE status = 'published';
    UPDATE public.publications
    SET status = 'published', published_by = p_staff_id, published_at = now()
    WHERE id = p_publication_id
    RETURNING * INTO selected_publication;
    RETURN selected_publication;
END;
$$;

REVOKE ALL ON FUNCTION public.preview_restore_publication(uuid, text, uuid) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.acknowledge_restore_publication(uuid, text, uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.preview_restore_publication(uuid, text, uuid) TO service_role;
GRANT EXECUTE ON FUNCTION public.acknowledge_restore_publication(uuid, text, uuid) TO service_role;
