CREATE OR REPLACE FUNCTION public.record_publication_preview(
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
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM auth.users
        WHERE id = p_staff_id
          AND raw_app_meta_data ->> 'staff' = 'true'
    ) THEN
        RAISE EXCEPTION 'Preview acknowledgement requires authorised staff' USING ERRCODE = '42501';
    END IF;

    SELECT * INTO selected_publication
    FROM public.publications
    WHERE id = p_publication_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Publication for preview was not found' USING ERRCODE = 'P0002';
    END IF;
    IF selected_publication.status <> 'pending_review' THEN
        RAISE EXCEPTION 'Preview acknowledgement is only valid for pending_review publications'
            USING ERRCODE = '23514';
    END IF;

    UPDATE public.publications
    SET previewed_by = p_staff_id,
        previewed_at = now()
    WHERE id = p_publication_id
    RETURNING * INTO selected_publication;
    RETURN selected_publication;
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
    IF selected_publication.previewed_at IS NULL THEN
        RAISE EXCEPTION 'Restore requires a successful preview acknowledgement' USING ERRCODE = '23514';
    END IF;
    IF selected_publication.previewed_by IS DISTINCT FROM p_staff_id THEN
        RAISE EXCEPTION 'Restore preview acknowledgement belongs to another staff member' USING ERRCODE = '23514';
    END IF;
    IF selected_publication.reviewed_at IS NULL THEN
        RAISE EXCEPTION 'Restore requires a review acknowledgement' USING ERRCODE = '23514';
    END IF;
    IF selected_publication.reviewed_by IS DISTINCT FROM p_staff_id THEN
        RAISE EXCEPTION 'Restore review acknowledgement belongs to another staff member' USING ERRCODE = '23514';
    END IF;

    UPDATE public.publications SET status = 'superseded' WHERE status = 'published';
    UPDATE public.publications
    SET status = 'published', published_by = p_staff_id, published_at = now()
    WHERE id = p_publication_id
    RETURNING * INTO selected_publication;
    RETURN selected_publication;
END;
$$;
