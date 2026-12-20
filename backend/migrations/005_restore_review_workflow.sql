CREATE TABLE IF NOT EXISTS public.publication_restore_reviews (
    publication_id uuid PRIMARY KEY REFERENCES public.publications(id) ON DELETE CASCADE,
    publication_sha256 text NOT NULL CHECK (publication_sha256 ~ '^[0-9a-f]{64}$'),
    reviewed_by uuid NOT NULL REFERENCES auth.users(id),
    reviewed_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.publication_restore_reviews ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.publication_restore_reviews FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.publication_restore_reviews TO service_role;

CREATE OR REPLACE FUNCTION public.review_restore_publication(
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
        RAISE EXCEPTION 'Restore review requires authorised staff' USING ERRCODE = '42501';
    END IF;

    SELECT * INTO selected_publication
    FROM public.publications
    WHERE id = p_publication_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Publication for restore review was not found' USING ERRCODE = 'P0002';
    END IF;
    IF selected_publication.status <> 'superseded' THEN
        RAISE EXCEPTION 'Only a superseded publication can receive a restore review' USING ERRCODE = '23514';
    END IF;
    IF selected_publication.sha256 <> p_publication_sha256 THEN
        RAISE EXCEPTION 'The restore review hash does not match the publication' USING ERRCODE = '23514';
    END IF;

    INSERT INTO public.publication_restore_reviews (
        publication_id, publication_sha256, reviewed_by, reviewed_at
    )
    VALUES (p_publication_id, p_publication_sha256, p_staff_id, now())
    ON CONFLICT (publication_id) DO UPDATE
    SET publication_sha256 = EXCLUDED.publication_sha256,
        reviewed_by = EXCLUDED.reviewed_by,
        reviewed_at = EXCLUDED.reviewed_at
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

    IF NOT FOUND THEN
        RAISE EXCEPTION 'A fresh restore review is required before restoration' USING ERRCODE = '23514';
    END IF;
    IF restore_review.publication_sha256 <> selected_publication.sha256 THEN
        RAISE EXCEPTION 'The restore review is stale for this PDF' USING ERRCODE = '23514';
    END IF;
    IF restore_review.reviewed_by IS DISTINCT FROM p_staff_id THEN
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

REVOKE ALL ON FUNCTION public.review_restore_publication(uuid, text, uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.review_restore_publication(uuid, text, uuid) TO service_role;
